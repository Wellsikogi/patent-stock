from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col,
    element_at,
    explode,
    regexp_extract,
    split,
    to_date,
    trim,
    when,
)


SEOUL_TZ = ZoneInfo("Asia/Seoul")


def parse_args() -> argparse.Namespace:
    """대상 날짜와 입출력 경로에 대한 CLI 인자를 파싱한다."""
    parser = argparse.ArgumentParser(description="Aggregate daily patent raw data with Spark")
    parser.add_argument("--target-date", help="Date in YYYYMMDD. Default is yesterday (Asia/Seoul)")
    parser.add_argument("--input-file", default=None, help="Raw JSON input path")
    parser.add_argument("--output-dir", default=None, help="Directory for aggregated JSON output")
    return parser.parse_args()


def resolve_base_dir() -> Path:
    """현재 스크립트 위치를 기준으로 data-pjt 기본 경로를 반환한다."""
    return Path(__file__).resolve().parents[2]


def resolve_target_date(raw_date: str | None) -> str:
    """입력 날짜를 검증하거나 Asia/Seoul 기준 대상 날짜(YYYYMMDD)를 계산한다."""
    if raw_date:
        datetime.strptime(raw_date, "%Y%m%d")
        return raw_date
    return (datetime.now(SEOUL_TZ) - timedelta(days=1)).strftime("%Y%m%d")


def build_spark() -> SparkSession:
    """일일 집계를 수행할 로컬 Spark 세션을 생성해 반환한다."""
    return (
        SparkSession.builder.appName("patent-daily-aggregate")
        .master("local[*]")
        .getOrCreate()
    )


def main() -> None:
    """일일 특허 원본 JSON을 키워드/카테고리 통계 JSON으로 집계한다."""
    args = parse_args()
    base_dir = resolve_base_dir()
    target_date = resolve_target_date(args.target_date)

    input_file = Path(args.input_file) if args.input_file else base_dir / "realtime" / f"patents_{target_date}.json"
    output_dir = Path(args.output_dir) if args.output_dir else base_dir / "spark" / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"patent_aggregate_{target_date}.json"

    spark = build_spark()
    try:
        raw_df = spark.read.option("multiLine", "true").json(str(input_file))

        if raw_df.rdd.isEmpty():
            result = {
                "target_date": target_date,
                "total_documents": 0,
                "category_counts": [],
                "daily_counts": [],
                "ipc_counts": [],
                "generated_at": datetime.now(SEOUL_TZ).isoformat(),
            }
            output_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps({"output_file": str(output_file), "total_documents": 0}, ensure_ascii=False))
            return

        # KIPRIS 응답에는 category/keywords 필드가 없다. ipcNumber(IPC 분류, "|"로 구분된
        # 다중 코드)의 첫 코드 앞 4자리(예: "A24F")를 분류 카테고리로, applicationDate(출원일,
        # YYYYMMDD 문자열)를 날짜 집계 기준으로 사용한다.
        normalized_df = (
            raw_df.withColumn("application_date", to_date(col("applicationDate"), "yyyyMMdd"))
            .withColumn("ipc_arr", split(col("ipcNumber").cast("string"), r"\|"))
            .withColumn("ipc_first", trim(element_at(col("ipc_arr"), 1)))
            .withColumn(
                "category",
                when(
                    regexp_extract(col("ipc_first"), r"^([A-Z]\d{2}[A-Z])", 1) != "",
                    regexp_extract(col("ipc_first"), r"^([A-Z]\d{2}[A-Z])", 1),
                ).otherwise("미분류"),
            )
        )

        total_documents = normalized_df.count()

        category_counts = [
            row.asDict()
            for row in normalized_df.groupBy("category")
            .count()
            .withColumnRenamed("count", "doc_count")
            .orderBy(col("doc_count").desc())
            .collect()
        ]

        daily_counts = [
            {
                "application_date": row["application_date"].isoformat() if row["application_date"] else None,
                "doc_count": row["doc_count"],
            }
            for row in normalized_df.groupBy("application_date")
            .count()
            .withColumnRenamed("count", "doc_count")
            .orderBy(col("application_date").asc())
            .collect()
        ]

        ipc_counts = [
            row.asDict()
            for row in normalized_df.select(explode(col("ipc_arr")).alias("ipc_code"))
            .withColumn("ipc_code", trim(col("ipc_code")))
            .filter(col("ipc_code") != "")
            .groupBy("ipc_code")
            .count()
            .withColumnRenamed("count", "doc_count")
            .orderBy(col("doc_count").desc(), col("ipc_code").asc())
            .collect()
        ]

        result = {
            "target_date": target_date,
            "total_documents": total_documents,
            "category_counts": category_counts,
            "daily_counts": daily_counts,
            "ipc_counts": ipc_counts,
            "generated_at": datetime.now(SEOUL_TZ).isoformat(),
        }

        output_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {
                    "output_file": str(output_file),
                    "total_documents": total_documents,
                    "category_count_rows": len(category_counts),
                },
                ensure_ascii=False,
            )
        )
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
