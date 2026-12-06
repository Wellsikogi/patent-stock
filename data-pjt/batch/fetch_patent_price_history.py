"""특허 공시(등록일) 전후의 주가를 그래프로 보여주기 위한 일별 시세 수집.

매칭된 특허(Patent.matched_stock_code)의 등록일부터 +7일(주말/공휴일 버퍼 포함, 실제로는
거래일 기준 3일 정도 확보 목적)까지 KIS 일자별 시세를 받아서 stock_price_daily에 저장한다.
실시간(틱) 파이프라인과는 무관하게, 과거 특정 기간만 한 번 조회하는 용도라 별도 스크립트로 둔다.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import date, datetime, timedelta

import psycopg2
import requests
from dotenv import load_dotenv

from kis_auth import get_kis_access_token

load_dotenv()

KIS_DAILY_PRICE_URL = "/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice"

UPSERT_PRICE_SQL = """
INSERT INTO stock_price_daily (company_id, trade_date, open, close, high, low, volume)
VALUES (%(company_id)s, %(trade_date)s, %(open)s, %(close)s, %(high)s, %(low)s, %(volume)s)
ON CONFLICT (company_id, trade_date) DO UPDATE SET
    open = EXCLUDED.open,
    close = EXCLUDED.close,
    high = EXCLUDED.high,
    low = EXCLUDED.low,
    volume = EXCLUDED.volume;
"""


def build_db_conn():
    return psycopg2.connect(
        host=os.getenv("STOCK_DB_HOST", "localhost"),
        port=os.getenv("STOCK_DB_PORT", "5432"),
        dbname=os.getenv("STOCK_DB_NAME", "stock"),
        user=os.getenv("STOCK_DB_USER", "ssafyuser"),
        password=os.getenv("STOCK_DB_PASSWORD", "ssafy"),
    )


def fetch_daily_prices(stock_code: str, start_date: date, end_date: date, token: str) -> list[dict]:
    """KIS 일자별 시세 조회. 영업일자(stck_bsop_date) 기준 오름차순으로 반환한다.

    토큰은 분당 1회 발급 제한이 있어서(여러 종목을 연속 조회할 때 매번 새로 받으면 막힘),
    호출하는 쪽에서 한 번만 발급받아 인자로 넘겨받는다.
    """
    app_key = os.getenv("KIS_APP_KEY")
    app_secret = os.getenv("KIS_APP_SECRET")
    base_url = os.getenv("KIS_URL", "https://openapi.koreainvestment.com:9443")

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "authorization": f"Bearer {token}",
        "appkey": app_key,
        "appsecret": app_secret,
        "tr_id": "FHKST03010100",
        "custtype": "P",
    }
    params = {
        "FID_COND_MRKT_DIV_CODE": "J",
        "FID_INPUT_ISCD": stock_code,
        "FID_INPUT_DATE_1": start_date.strftime("%Y%m%d"),
        "FID_INPUT_DATE_2": end_date.strftime("%Y%m%d"),
        "FID_PERIOD_DIV_CODE": "D",
        "FID_ORG_ADJ_PRC": "0",
    }

    response = requests.get(f"{base_url}{KIS_DAILY_PRICE_URL}", headers=headers, params=params, timeout=10)
    if response.status_code != 200:
        print(f"⚠️ KIS 일자별 시세 조회 실패({stock_code}): {response.status_code} {response.text}")
        return []

    data = response.json()
    rows = data.get("output2") or []

    records = []
    for row in rows:
        bsop_date = row.get("stck_bsop_date")
        if not bsop_date:
            continue
        try:
            records.append({
                "trade_date": datetime.strptime(bsop_date, "%Y%m%d").date(),
                "open": float(row["stck_oprc"]),
                "close": float(row["stck_clpr"]),
                "high": float(row["stck_hgpr"]),
                "low": float(row["stck_lwpr"]),
                "volume": int(row["acml_vol"]),
            })
        except (KeyError, ValueError):
            continue

    records.sort(key=lambda r: r["trade_date"])
    return records


def get_company_id(conn, ticker: str) -> int | None:
    with conn.cursor() as cur:
        cur.execute("SELECT company_id FROM companies WHERE ticker = %s", (ticker,))
        row = cur.fetchone()
        return row[0] if row else None


def save_prices(conn, company_id: int, records: list[dict]) -> int:
    with conn, conn.cursor() as cur:
        for record in records:
            cur.execute(UPSERT_PRICE_SQL, {"company_id": company_id, **record})
    return len(records)


def fetch_and_save_for_patent(conn, patent_id: int, token: str) -> dict:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT register_date, matched_stock_code FROM recommand_patent WHERE id = %s",
            (patent_id,),
        )
        row = cur.fetchone()

    if row is None:
        return {"patent_id": patent_id, "status": "not_found"}

    register_date, stock_code = row
    if register_date is None or stock_code is None:
        return {"patent_id": patent_id, "status": "skipped_no_match_or_date"}

    yesterday = date.today() - timedelta(days=1)
    end_date = min(register_date + timedelta(days=7), yesterday)
    if end_date < register_date:
        return {"patent_id": patent_id, "status": "skipped_future_register_date"}

    company_id = get_company_id(conn, stock_code)
    if company_id is None:
        return {"patent_id": patent_id, "status": "skipped_company_not_found", "stock_code": stock_code}

    records = fetch_daily_prices(stock_code, register_date, end_date, token)
    saved = save_prices(conn, company_id, records)
    return {"patent_id": patent_id, "stock_code": stock_code, "status": "saved", "days": saved}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="특허 공시 전후 주가(일별 시세) 수집")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--patent-id", type=int, help="특정 특허 1건만 처리")
    group.add_argument("--all-matched", action="store_true", help="매칭된 특허 전체를 처리")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    conn = build_db_conn()
    token = get_kis_access_token()
    try:
        if args.patent_id:
            result = fetch_and_save_for_patent(conn, args.patent_id, token)
            print(json.dumps(result, ensure_ascii=False, default=str))
        else:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM recommand_patent WHERE matched_stock_code IS NOT NULL")
                patent_ids = [row[0] for row in cur.fetchall()]
            results = []
            for pid in patent_ids:
                results.append(fetch_and_save_for_patent(conn, pid, token))
                time.sleep(0.3)  # KIS Open API 초당 호출 제한 대비
            print(json.dumps({"total": len(results), "results": results}, ensure_ascii=False, default=str))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
