from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg2

SEOUL_TZ = ZoneInfo("Asia/Seoul")

UPSERT_SQL = """
INSERT INTO recommand_sectorhotscore (
    date, sector_name, sector_trade_value, top_stock_name, top_stock_trade_value,
    hot_score, patent_count, momentum_norm, patent_norm, final_hot_score
) VALUES (
    %(date)s, %(sector_name)s, %(sector_trade_value)s, %(top_stock_name)s, %(top_stock_trade_value)s,
    %(hot_score)s, %(patent_count)s, %(momentum_norm)s, %(patent_norm)s, %(final_hot_score)s
)
ON CONFLICT (date, sector_name) DO UPDATE SET
    sector_trade_value = EXCLUDED.sector_trade_value,
    top_stock_name = EXCLUDED.top_stock_name,
    top_stock_trade_value = EXCLUDED.top_stock_trade_value,
    hot_score = EXCLUDED.hot_score,
    patent_count = EXCLUDED.patent_count,
    momentum_norm = EXCLUDED.momentum_norm,
    patent_norm = EXCLUDED.patent_norm,
    final_hot_score = EXCLUDED.final_hot_score;
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="final_hot_sectors.json을 Postgres(recommand_sectorhotscore)에 적재")
    parser.add_argument("--target-date", help="YYYY-MM-DD. 기본값은 어제(Asia/Seoul)")
    return parser.parse_args()


def resolve_target_date(raw_date: str | None) -> str:
    if raw_date:
        datetime.strptime(raw_date, "%Y-%m-%d")
        return raw_date
    return (datetime.now(SEOUL_TZ) - timedelta(days=1)).strftime("%Y-%m-%d")


def build_db_conn():
    return psycopg2.connect(
        host=os.getenv("STOCK_DB_HOST", "postgres"),
        port=os.getenv("STOCK_DB_PORT", "5432"),
        dbname=os.getenv("STOCK_DB_NAME", "stock"),
        user=os.getenv("STOCK_DB_USER", "ssafyuser"),
        password=os.getenv("STOCK_DB_PASSWORD", "ssafy"),
    )


def main() -> None:
    args = parse_args()
    target_date = resolve_target_date(args.target_date)
    base_dir = Path(__file__).resolve().parents[1]

    score_file = base_dir / "data" / "processed" / "final_hot_sectors" / target_date / "final_hot_sectors.json"
    if not score_file.exists():
        print(f"❌ final_hot_sectors.json을 찾을 수 없습니다: {score_file}")
        return

    with open(score_file, "r", encoding="utf-8") as f:
        sector_rows = json.load(f)

    rows_to_upsert = [
        {
            "date": target_date,
            "sector_name": row.get("sector_name"),
            "sector_trade_value": int(row.get("sector_trade_value")),
            "top_stock_name": row.get("top_stock_name"),
            "top_stock_trade_value": int(row.get("top_stock_trade_value")),
            "hot_score": row.get("hot_score"),
            "patent_count": row.get("patent_count"),
            "momentum_norm": row.get("momentum_norm"),
            "patent_norm": row.get("patent_norm"),
            "final_hot_score": row.get("final_hot_score"),
        }
        for row in sector_rows
    ]

    conn = build_db_conn()
    try:
        with conn, conn.cursor() as cur:
            for row in rows_to_upsert:
                cur.execute(UPSERT_SQL, row)
    finally:
        conn.close()

    print(
        json.dumps(
            {"target_date": target_date, "total": len(rows_to_upsert), "status": "loaded"},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
