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
INSERT INTO recommand_sectortopstock (
    date, sector_code, sector_name, market, stock_code, stock_name, trade_value
) VALUES (
    %(date)s, %(sector_code)s, %(sector_name)s, %(market)s, %(stock_code)s, %(stock_name)s, %(trade_value)s
)
ON CONFLICT (date, sector_code, stock_code) DO UPDATE SET
    sector_name = EXCLUDED.sector_name,
    market = EXCLUDED.market,
    stock_name = EXCLUDED.stock_name,
    trade_value = EXCLUDED.trade_value;
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="trade_ranking.json을 Postgres(recommand_sectortopstock)에 적재")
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

    stock_file = base_dir / "data" / "raw" / "stock" / target_date / "trade_ranking.json"
    if not stock_file.exists():
        print(f"❌ trade_ranking.json을 찾을 수 없습니다: {stock_file}")
        return

    with open(stock_file, "r", encoding="utf-8") as f:
        stock_rows = json.load(f)

    rows_to_upsert = [
        {
            "date": target_date,
            "sector_code": row.get("sector_code"),
            "sector_name": row.get("sector_name"),
            "market": row.get("market"),
            "stock_code": row.get("stock_code"),
            "stock_name": row.get("stock_name"),
            "trade_value": int(row.get("trade_value")),
        }
        for row in stock_rows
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
