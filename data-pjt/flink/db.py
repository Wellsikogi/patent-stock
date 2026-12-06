from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

import psycopg

UPSERT_TICK_SQL = """
INSERT INTO stock_ticks_realtime (company_id, ts, price, volume, bid_ask_price)
VALUES (%(company_id)s, %(ts)s, %(price)s, %(volume)s, %(bid_ask_price)s)
ON CONFLICT (company_id, ts)
DO UPDATE SET
    price = EXCLUDED.price,
    volume = EXCLUDED.volume,
    bid_ask_price = EXCLUDED.bid_ask_price;
"""

UPSERT_OHLCV_SQL = """
INSERT INTO stock_ohlcv_1min (company_id, window_start, mean, volume)
VALUES (%(company_id)s, %(window_start)s, %(mean)s, %(volume)s)
ON CONFLICT (company_id, window_start)
DO UPDATE SET
    mean   = EXCLUDED.mean,
    volume = EXCLUDED.volume;
"""


@dataclass
class PostgresConfig:
    host: str
    port: int
    dbname: str
    user: str
    password: str


class PostgresSink:
    def __init__(self, config: PostgresConfig):
        self.config = config
        self.conn = None

    def open(self) -> None:
        self.conn = psycopg.connect(
            host=self.config.host,
            port=self.config.port,
            dbname=self.config.dbname,
            user=self.config.user,
            password=self.config.password,
        )
        self.conn.autocommit = False

    def close(self) -> None:
        if self.conn:
            self.conn.close()
            self.conn = None

    def upsert_tick(self, tick_payload: Dict[str, Any]) -> None:
        with self.conn.cursor() as cursor:
            cursor.execute(UPSERT_TICK_SQL, tick_payload)
            self.conn.commit()

    def upsert_ohlcv(self, ohlcv_payload: Dict[str, Any]) -> None:
        with self.conn.cursor() as cursor:
            cursor.execute(UPSERT_OHLCV_SQL, ohlcv_payload)
            self.conn.commit()
