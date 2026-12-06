from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg2

SEOUL_TZ = ZoneInfo("Asia/Seoul")

# backend-pjt(Django)의 recommand.models.Patent와 동일 매칭 규칙이어야 함.
# combine_hot_score.py의 정규화 로직과도 일치시켜서, "분야별 특허 개수"(SectorHotScore)와
# "분야별 특허 목록"(Patent.sector_name)이 서로 다른 결과를 내지 않게 한다.
_CORP_SUFFIXES = ["주식회사", "(주)", "(유)", "Co., Ltd.", "Co.,Ltd."]
_BRAND_ALIASES = {
    "엘지": "LG",
    "에스케이": "SK",
    "케이티": "KT",
    "지에스": "GS",
    "씨제이": "CJ",
    "케이비": "KB",
    "디비": "DB",
    "에이치디": "HD",
    "엘에스": "LS",
    "엔에이치엔": "NHN",
}

# backend-pjt/recommand/constants.py, data-pjt/scripts/combine_hot_score.py의
# MAIN_SECTORS와 반드시 동기화할 것 (셋 다 같은 리스트를 따로 들고 있음).
# KIS의 "업종별 거래대금 상위" 조회는 업종코드 단위로 따로 호출되기 때문에, 같은 종목이
# 여러 업종 조회에 동시에 상위로 걸릴 수 있음(예: SK하이닉스가 전기·전자와 제조 양쪽에 등장).
# 그래서 종목명 -> 분야명 매핑은 "마지막 값 우선"이 아니라 "주요 6분야 우선"으로 결정한다.
MAIN_SECTORS = [
    "전기·전자",
    "화학",
    "제약",
    "운송장비·부품",
    "기계·장비",
    "IT 서비스",
]

# 상장사와 매칭은 됐지만 업종이 MAIN_SECTORS 6개 밖인 경우(예: 유통, 건설 등)에 쓰는 카테고리.
# hot 분야 랭킹(combine_hot_score.py)에는 안 들어가고, 특허 카테고리 탭 표시에만 쓰는 용도.
# 아예 매칭이 안 된 경우(비상장/개인 출원인)는 여전히 None으로 남겨서 둘을 구분한다.
ETC_CATEGORY = "기타"

UPSERT_PATENT_SQL = """
INSERT INTO recommand_patent (
    application_number, application_date, register_number, register_date,
    register_status, open_number, open_date, publication_number, publication_date,
    applicant_name, invention_title, abstract, ipc_number, drawing_url, big_drawing_url,
    sector_name, matched_stock_code, matched_stock_name
) VALUES (
    %(application_number)s, %(application_date)s, %(register_number)s, %(register_date)s,
    %(register_status)s, %(open_number)s, %(open_date)s, %(publication_number)s, %(publication_date)s,
    %(applicant_name)s, %(invention_title)s, %(abstract)s, %(ipc_number)s, %(drawing_url)s, %(big_drawing_url)s,
    %(sector_name)s, %(matched_stock_code)s, %(matched_stock_name)s
)
ON CONFLICT (application_number) DO UPDATE SET
    application_date = EXCLUDED.application_date,
    register_number = EXCLUDED.register_number,
    register_date = EXCLUDED.register_date,
    register_status = EXCLUDED.register_status,
    open_number = EXCLUDED.open_number,
    open_date = EXCLUDED.open_date,
    publication_number = EXCLUDED.publication_number,
    publication_date = EXCLUDED.publication_date,
    applicant_name = EXCLUDED.applicant_name,
    invention_title = EXCLUDED.invention_title,
    abstract = EXCLUDED.abstract,
    ipc_number = EXCLUDED.ipc_number,
    drawing_url = EXCLUDED.drawing_url,
    big_drawing_url = EXCLUDED.big_drawing_url,
    sector_name = EXCLUDED.sector_name,
    matched_stock_code = EXCLUDED.matched_stock_code,
    matched_stock_name = EXCLUDED.matched_stock_name;
"""


def normalize_name(name: str | None) -> str:
    if not name:
        return ""
    cleaned = name
    for suffix in _CORP_SUFFIXES:
        cleaned = cleaned.replace(suffix, "")
    cleaned = cleaned.strip()
    for korean_brand, latin_brand in _BRAND_ALIASES.items():
        if cleaned.startswith(korean_brand):
            cleaned = latin_brand + cleaned[len(korean_brand):]
            break
    return cleaned.strip()


def match_stock(raw_applicant_name, name_to_sector, name_to_stock):
    """출원인명은 '삼성전자주식회사|삼성디스플레이 주식회사'처럼 '|'로 여러 명이
    같이 올 수 있다. 하나씩 나눠서 비교해야 일부만 상장사인 경우도 매칭된다."""
    if not raw_applicant_name:
        return None, None
    for candidate in raw_applicant_name.split("|"):
        key = normalize_name(candidate)
        if key in name_to_sector:
            raw_sector = name_to_sector[key]
            sector = raw_sector if raw_sector in MAIN_SECTORS else ETC_CATEGORY
            return sector, name_to_stock.get(key)
    return None, None


def parse_date(value: str | None):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y%m%d").date().isoformat()
    except ValueError:
        return None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="특허 원본을 분야/종목 매칭 후 Postgres(recommand_patent)에 적재")
    parser.add_argument("--target-date", help="YYYYMMDD. 기본값은 어제(Asia/Seoul)")
    return parser.parse_args()


def resolve_target_date(raw_date: str | None) -> str:
    if raw_date:
        datetime.strptime(raw_date, "%Y%m%d")
        return raw_date
    return (datetime.now(SEOUL_TZ) - timedelta(days=1)).strftime("%Y%m%d")


def find_patent_file(base_dir: Path, target_date: str) -> Path | None:
    candidates = [
        base_dir / "realtime" / f"patents_{target_date}.json",
        base_dir / "long_term_archive" / f"patent_{target_date}.json",
    ]
    return next((p for p in candidates if p.exists()), None)


def load_stock_mapping(base_dir: Path) -> tuple[dict, dict]:
    """종목명 -> (분야, 종목코드) 매핑을 만든다.

    "이 회사가 어느 업종인가"는 거의 안 바뀌는 정보라서, 특허의 등록일과 같은 날짜의
    trade_ranking.json만 보면 그날 수집분에 없는 회사는 영영 매칭이 안 된다(상장사인데도
    그날 업종 상위 N위 밖이었거나, 그날 자체에 주식 수집이 없었던 경우). 그래서 날짜를
    가리지 않고 data/raw/stock/ 밑의 모든 trade_ranking.json을 합쳐서 매핑 후보를 최대한 넓힌다.
    """
    stock_dir = base_dir / "data" / "raw" / "stock"
    stock_files = sorted(stock_dir.glob("*/trade_ranking.json"))
    if not stock_files:
        print(f"⚠️ trade_ranking.json이 하나도 없어 분야 매칭 없이 적재합니다: {stock_dir}")
        return {}, {}

    name_to_sector, name_to_stock = {}, {}
    for stock_file in stock_files:
        with open(stock_file, "r", encoding="utf-8") as f:
            stock_rows = json.load(f)

        for row in stock_rows:
            key = normalize_name(row.get("stock_name"))
            if not key:
                continue
            candidate_sector = row.get("sector_name")
            existing_sector = name_to_sector.get(key)
            # 같은 종목이 여러 업종/날짜에 중복으로 걸렸을 때, 주요 6분야가 있으면 그걸 우선한다.
            if existing_sector is None or (
                candidate_sector in MAIN_SECTORS and existing_sector not in MAIN_SECTORS
            ):
                name_to_sector[key] = candidate_sector
                name_to_stock[key] = {"stock_code": row.get("stock_code"), "stock_name": row.get("stock_name")}
    return name_to_sector, name_to_stock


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

    patent_file = find_patent_file(base_dir, target_date)
    if patent_file is None:
        print(f"❌ 특허 원본 파일을 찾을 수 없습니다: {target_date}")
        return

    with open(patent_file, "r", encoding="utf-8") as f:
        patent_rows = json.load(f)

    name_to_sector, name_to_stock = load_stock_mapping(base_dir)

    rows_to_upsert = []
    matched = 0
    for row in patent_rows:
        sector_name, stock = match_stock(row.get("applicantName"), name_to_sector, name_to_stock)
        if sector_name:
            matched += 1

        rows_to_upsert.append({
            "application_number": row.get("applicationNumber"),
            "application_date": parse_date(row.get("applicationDate")),
            "register_number": row.get("registerNumber") or "",
            "register_date": parse_date(row.get("registerDate")),
            "register_status": row.get("registerStatus") or "",
            "open_number": row.get("openNumber") or "",
            "open_date": parse_date(row.get("openDate")),
            "publication_number": row.get("publicationNumber"),
            "publication_date": parse_date(row.get("publicationDate")),
            "applicant_name": row.get("applicantName") or "",
            "invention_title": row.get("inventionTitle") or "",
            "abstract": row.get("astrtCont") or "",
            "ipc_number": row.get("ipcNumber") or "",
            "drawing_url": row.get("drawing") or "",
            "big_drawing_url": row.get("bigDrawing") or "",
            "sector_name": sector_name,
            "matched_stock_code": stock["stock_code"] if stock else None,
            "matched_stock_name": stock["stock_name"] if stock else None,
        })

    conn = build_db_conn()
    try:
        with conn, conn.cursor() as cur:
            for row in rows_to_upsert:
                cur.execute(UPSERT_PATENT_SQL, row)
    finally:
        conn.close()

    total = len(rows_to_upsert)
    print(
        json.dumps(
            {
                "target_date": target_date,
                "total": total,
                "matched": matched,
                "unmatched": total - matched,
                "status": "loaded",
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
