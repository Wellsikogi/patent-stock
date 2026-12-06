"""
DART 기업 고유번호 API → companies 테이블 적재.

흐름:
  1. https://opendart.fss.or.kr/api/corpCode.xml 에서 ZIP 다운로드
  2. 메모리에서 압축 해제 → CORPCODE.xml 파싱
  3. stock_code(DART) 있는 상장 기업만 필터링
  4. companies 테이블에 upsert (ticker 기준)

실행 전 postgres/004_add_ticker_unique.sql 마이그레이션 적용 필요:
  docker exec -i postgres psql -U ssafyuser -d stock < postgres/004_add_ticker_unique.sql
"""

from __future__ import annotations

import io
import os
import zipfile
import xml.etree.ElementTree as ET
from dotenv import load_dotenv

import requests
import psycopg2 as psycopg

load_dotenv()

DART_CORP_CODE_URL = "https://opendart.fss.or.kr/api/corpCode.xml"

UPSERT_SQL = """
INSERT INTO companies (company_name, corp_code, ticker, market_type)
VALUES (%(company_name)s, %(corp_code)s, %(ticker)s, %(market_type)s)
ON CONFLICT (ticker)
DO UPDATE SET
    company_name = EXCLUDED.company_name,
    corp_code    = EXCLUDED.corp_code;
"""


def get_db_conn() -> psycopg.Connection:
    return psycopg.connect(
        host=os.getenv("PG_HOST", "postgres"),
        port=int(os.getenv("PG_PORT", "5432")),
        dbname=os.getenv("PG_DB", "stock"),
        user=os.getenv("PG_USER", "ssafyuser"),
        password=os.getenv("PG_PASSWORD", "ssafy"),
    )


def fetch_corp_codes() -> list[dict]:
    api_key = os.getenv("DART_API_KEY", "").strip()
    if not api_key:
        raise ValueError("DART_API_KEY가 .env에 설정되지 않았습니다.")

    resp = requests.get(
        DART_CORP_CODE_URL,
        params={"crtfc_key": api_key},
        timeout=60,
    )
    resp.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        with zf.open("CORPCODE.xml") as xml_file:
            tree = ET.parse(xml_file)

    records = []
    for item in tree.getroot().findall("list"):
        stock_code = item.findtext("stock_code", "").strip()
        if not stock_code:
            continue

        records.append({
            "company_name": item.findtext("corp_name", "").strip(),
            "corp_code": item.findtext("corp_code", "").strip(),
            "ticker": stock_code,
            "market_type": "",
        })

    return records


def upsert_companies(records: list[dict]) -> int:
    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.executemany(UPSERT_SQL, records)
        conn.commit()
    return len(records)


def main() -> None:
    print("DART 기업 고유번호 수집 시작...")
    records = fetch_corp_codes()
    print(f"상장 기업 {len(records)}개 파싱 완료")

    count = upsert_companies(records)
    print(f"companies 테이블 적재 완료: {count}개 행")


if __name__ == "__main__":
    main()
