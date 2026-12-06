from __future__ import annotations

import logging
import os
from pathlib import Path
import sys
from datetime import datetime
from typing import Any, Dict, Optional

from pyflink.common import SimpleStringSchema, Time, WatermarkStrategy
from pyflink.datastream import StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import KafkaOffsetsInitializer, KafkaSource
from pyflink.datastream.functions import MapFunction, ProcessWindowFunction, RuntimeContext
from pyflink.datastream.window import TumblingProcessingTimeWindows

try:
    from .db import PostgresConfig, PostgresSink
    from .transforms import normalize_tick_payload, parse_json_message, to_tick_row, validate_stock_event
except ImportError:
    from db import PostgresConfig, PostgresSink
    from transforms import normalize_tick_payload, parse_json_message, to_tick_row, validate_stock_event


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("stock-consumer")


def configure_connector_jars(env: StreamExecutionEnvironment) -> None:
    default_dir = Path(__file__).resolve().parent / "jars"
    raw_jar_paths = os.getenv("FLINK_PIPELINE_JARS")

    normalized_uris = []
    if raw_jar_paths:
        candidates = [item.strip() for item in raw_jar_paths.split(",") if item.strip()]
    else:
        candidates = [str(path) for path in sorted(default_dir.glob("*.jar"))]

    for jar_path in candidates:
        path = Path(jar_path).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"Kafka connector JAR not found: {path}")
        normalized_uris.append(path.as_uri())

    if not normalized_uris:
        raise ValueError("FLINK_PIPELINE_JARS is empty")

    env.add_jars(*normalized_uris)


def parse_and_validate(
    raw_message: str,
    ticker_map: Optional[Dict[str, int]] = None,
) -> Optional[Dict[str, Any]]:
    payload = parse_json_message(raw_message)
    if payload is None:
        logger.warning("Skip invalid JSON message")
        return None

    payload = normalize_tick_payload(payload, ticker_map=ticker_map)
    if payload is None:
        logger.warning("Skip unsupported payload format: %s", raw_message)
        return None

    event = validate_stock_event(payload)
    if event is None:
        logger.warning("Skip invalid schema message: %s", payload)
        return None

    return to_tick_row(event)


class ParseAndValidateMap(MapFunction):
    """Flink MapFunction: startup 시 PostgreSQL companies 테이블에서
    ticker → company_id 맵을 로드하여 Kafka 메시지를 파싱·검증합니다.
    """

    def __init__(self, pg_config: PostgresConfig):
        self.pg_config = pg_config
        self.ticker_map: Dict[str, int] = {}

    def open(self, runtime_context: RuntimeContext) -> None:
        import psycopg

        conn = psycopg.connect(
            host=self.pg_config.host,
            port=self.pg_config.port,
            dbname=self.pg_config.dbname,
            user=self.pg_config.user,
            password=self.pg_config.password,
        )
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT ticker, company_id FROM companies")
                self.ticker_map = {row[0]: row[1] for row in cur.fetchall()}
        finally:
            conn.close()

        logger.info(
            "Loaded ticker\u2192company_id map from DB: %d tickers (%s)",
            len(self.ticker_map),
            list(self.ticker_map.keys()),
        )
        if not self.ticker_map:
            logger.warning(
                "No ticker mapping found in companies table. "
                "Messages may be dropped unless TICKER_COMPANY_MAP is set."
            )

    def map(self, raw_message: str) -> Optional[Dict[str, Any]]:
        return parse_and_validate(raw_message, ticker_map=self.ticker_map)


class PostgresUpsertMap(MapFunction):
    def __init__(self, pg_config: PostgresConfig):
        self.pg_config = pg_config
        self.db: Optional[PostgresSink] = None

    def open(self, runtime_context: RuntimeContext) -> None:
        self.db = PostgresSink(self.pg_config)
        self.db.open()
        logger.info("Connected to PostgreSQL sink")

    def map(self, value: Dict[str, Any]) -> Dict[str, Any]:
        if self.db is None:
            raise RuntimeError("Postgres sink is not initialized")

        self.db.upsert_tick(value)
        return value

    def close(self) -> None:
        if self.db is not None:
            self.db.close()
            logger.info("Closed PostgreSQL sink")


class OHLCVWindowFunction(ProcessWindowFunction):
    """1분 텀블링 윈도우 내 틱 데이터를 mean + volume으로 집계합니다."""

    def process(self, key, context, elements):
        prices = [float(e['price']) for e in elements]
        if not prices:
            return

        total_volume = sum(int(e['volume']) for e in elements)
        window_start = datetime.fromtimestamp(context.window().start / 1000)

        yield {
            'company_id': key,
            'window_start': window_start,
            'mean': sum(prices) / len(prices),
            'volume': total_volume,
        }


class OHLCVUpsertMap(MapFunction):
    def __init__(self, pg_config: PostgresConfig):
        self.pg_config = pg_config
        self.db: Optional[PostgresSink] = None

    def open(self, runtime_context: RuntimeContext) -> None:
        self.db = PostgresSink(self.pg_config)
        self.db.open()
        logger.info("Connected to PostgreSQL sink (OHLCV 1min)")

    def map(self, value: Dict[str, Any]) -> Dict[str, Any]:
        if self.db is None:
            raise RuntimeError("Postgres sink is not initialized")
        self.db.upsert_ohlcv(value)
        return value

    def close(self) -> None:
        if self.db is not None:
            self.db.close()
            logger.info("Closed PostgreSQL sink (OHLCV 1min)")


def build_kafka_source() -> KafkaSource:
    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092")
    topics = os.getenv("KAFKA_TOPICS", "test-topic")
    group_id = os.getenv("KAFKA_GROUP_ID", "stock-flink-consumer")

    topic_list = [topic.strip() for topic in topics.split(",") if topic.strip()]
    if not topic_list:
        raise ValueError("KAFKA_TOPICS is empty")

    return (
        KafkaSource.builder()
        .set_bootstrap_servers(bootstrap_servers)
        .set_topics(*topic_list)
        .set_group_id(group_id)
        .set_starting_offsets(KafkaOffsetsInitializer.latest())
        .set_value_only_deserializer(SimpleStringSchema())
        .build()
    )


def build_postgres_config() -> PostgresConfig:
    return PostgresConfig(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", "5432")),
        dbname=os.getenv("PG_DB", "stock"),
        user=os.getenv("PG_USER", "ssafyuser"),
        password=os.getenv("PG_PASSWORD", "ssafy"),
    )


def main() -> None:
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(int(os.getenv("FLINK_PARALLELISM", "1")))
    env.set_python_executable(sys.executable)
    configure_connector_jars(env)

    pg_config = build_postgres_config()
    kafka_source = build_kafka_source()
    parsed = (
        env.from_source(kafka_source, WatermarkStrategy.no_watermarks(), "kafka-stock-source")
        .map(ParseAndValidateMap(pg_config))   # DB에서 ticker map 로드 후 파싱·검증
        .filter(lambda item: item is not None)
    )

    # 1분 텀블링 윈도우 집계 → stock_ohlcv_1min 저장
    (
        parsed
        .key_by(lambda row: row['company_id'])
        .window(TumblingProcessingTimeWindows.of(Time.minutes(1)))
        .process(OHLCVWindowFunction())
        .map(OHLCVUpsertMap(pg_config))
        .print()
    )
    env.execute("stock-kafka-flink-ohlcv-consumer")


if __name__ == "__main__":
    main()
