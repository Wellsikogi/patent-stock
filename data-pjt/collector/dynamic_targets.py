"""웹소켓이 구독해야 할 종목코드 목록을 계산한다.

관심분야가 6개뿐이라, 모든 유저가 어떤 조합으로 고르든 후보의 최대치는
"6개 분야 x 분야당 N개"로 고정된다(N=6이면 최대 36개). 이게 KIS 개인 계정 웹소켓의
세션당 구독 제한(보통 40개 안팎)에 한참 못 미치므로, "지금 누가 어느 분야를 골랐는지"로
좁히지 않고 6개 분야를 항상 전부 구독해둔다 — 그래야 유저가 관심분야를 바꾼 순간 바로
그 분야의 실시간 가격이 이미 준비돼 있다(구독 갱신 주기를 기다릴 필요가 없음).
N=6인 이유: 대시보드 "맞춤 종목 추천"이 분야당 최대 6개까지 보여주므로, 화면에 뜨는
종목은 전부 실시간 가격이 있어야 한다(recommand/constants.py MAIN_SECTORS와 동기화).
"""
from __future__ import annotations

import os

import psycopg2

# backend-pjt/recommand/constants.py, data-pjt/batch/load_patents_to_postgres.py,
# data-pjt/scripts/combine_hot_score.py와 반드시 동기화할 것.
MAIN_SECTORS = [
    "전기·전자",
    "화학",
    "제약",
    "운송장비·부품",
    "기계·장비",
    "IT 서비스",
]

PER_SECTOR_LIMIT = 6

QUERY = """
WITH latest AS (
    SELECT MAX(date) AS d FROM recommand_sectortopstock
),
ranked AS (
    SELECT stock_code, sector_name,
           ROW_NUMBER() OVER (PARTITION BY sector_name ORDER BY trade_value DESC) AS rn
    FROM recommand_sectortopstock, latest
    WHERE date = latest.d AND sector_name = ANY(%(main_sectors)s)
)
SELECT DISTINCT stock_code FROM ranked WHERE rn <= %(per_sector_limit)s;
"""


def build_db_conn():
    return psycopg2.connect(
        host=os.getenv("STOCK_DB_HOST", "localhost"),
        port=os.getenv("STOCK_DB_PORT", "5432"),
        dbname=os.getenv("STOCK_DB_NAME", "stock"),
        user=os.getenv("STOCK_DB_USER", "ssafyuser"),
        password=os.getenv("STOCK_DB_PASSWORD", "ssafy"),
    )


def get_target_stock_codes(per_sector_limit: int = PER_SECTOR_LIMIT) -> list[str]:
    """지금 구독해야 할 종목코드 목록을 반환한다. 데이터가 전혀 없으면 빈 리스트."""
    conn = build_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(QUERY, {"main_sectors": MAIN_SECTORS, "per_sector_limit": per_sector_limit})
            return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


if __name__ == "__main__":
    codes = get_target_stock_codes()
    print(f"구독 대상 {len(codes)}개: {codes}")
