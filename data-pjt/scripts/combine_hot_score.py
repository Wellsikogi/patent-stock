from __future__ import annotations

import argparse
import glob
import json
import math
import os
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

# 최종 점수 = MOMENTUM_WEIGHT * 정규화(모멘텀) + PATENT_WEIGHT * 정규화(특허건수)
# 모멘텀(거래대금)은 매일 나오는 안정적 신호, 특허는 등록 건수가 들쑥날쑥(0건인 날도 많음)한
# 보조 신호라서 모멘텀 비중을 더 둠. 비율 합이 1이 되도록 유지할 것.
MOMENTUM_WEIGHT = 0.7
PATENT_WEIGHT = 0.3

# 특허는 하루 단위로 보면 등록이 없는 날이 많아 신호가 거의 항상 0이 됨.
# -> 대상일 포함 최근 N일치를 합산해서 분야별 특허 건수를 계산한다.
PATENT_LOOKBACK_DAYS = 7

# UI에 노출할 6개 주요 분야. backend-pjt/recommand/constants.py,
# data-pjt/batch/load_patents_to_postgres.py와 반드시 동기화할 것.
# hot 분야 랭킹은 이 6개 안에서만 경쟁시키고, 나머지 업종은 정규화 전에 제외한다
# (다 합쳐서 "기타"로 만들면 거래대금 총합이 커져서 진짜 핫한 분야를 가릴 수 있음).
MAIN_SECTORS = [
    "전기·전자",
    "화학",
    "제약",
    "운송장비·부품",
    "기계·장비",
    "IT 서비스",
]

# 출원인명/종목명 비교 시 무시할 법인 표기
_CORP_SUFFIXES = ["주식회사", "(주)", "(유)", "Co., Ltd.", "Co.,Ltd."]

# KIPRIS 출원인명은 한글 음역("엘지화학")인데 주식 종목명은 영문 브랜드("LG화학")인
# 경우가 흔해서, 자주 쓰이는 대기업 브랜드만 수동으로 동기화한다 (필요시 계속 추가).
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


def normalize_name(name: str | None) -> str:
    """출원인명/종목명을 단순 비교가 가능하도록 정규화한다."""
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


def match_sector(raw_applicant_name: str | None, name_to_sector: dict[str, str]) -> str | None:
    """출원인명은 '삼성전자주식회사|삼성디스플레이 주식회사'처럼 '|'로 여러 명이
    같이 올 수 있다. 하나씩 나눠서 비교해야 일부만 상장사인 경우도 매칭된다."""
    if not raw_applicant_name:
        return None
    for candidate in raw_applicant_name.split("|"):
        sector = name_to_sector.get(normalize_name(candidate))
        if sector:
            return sector
    return None


def min_max_normalize(values: list[float]) -> list[float]:
    """리스트를 0~100 범위로 정규화. 값이 모두 같으면(혹은 1개뿐이면) 0으로 처리."""
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi == lo:
        return [0.0 for _ in values]
    return [round((v - lo) / (hi - lo) * 100, 2) for v in values]


def log_min_max_normalize(values: list[float]) -> list[float]:
    """log1p를 먼저 적용한 뒤 0~100으로 정규화한다. 6개 분야 중 하나가(주로 전기·전자,
    삼성전자/SK하이닉스 때문에) 압도적으로 커서 나머지가 전부 0 근처로 눌리는 걸 완화한다."""
    return min_max_normalize([math.log1p(v) for v in values])


def load_patent_rows_for_lookback(base_dir: Path, target_date: str, lookback_days: int) -> list[dict]:
    """대상일을 포함해 최근 lookback_days일치 특허 raw 데이터를 모두 모아서 합친다.
    당일치는 아직 realtime/에 있을 수 있고, 지난 날짜는 patent_daily_batch의
    archive_raw 단계에서 long_term_archive/로 옮겨지므로 두 위치를 모두 확인한다.
    """
    target_dt = datetime.strptime(target_date, "%Y-%m-%d")
    all_rows: list[dict] = []

    for offset in range(lookback_days):
        day = target_dt - timedelta(days=offset)
        day_compact = day.strftime("%Y%m%d")

        candidates = [
            base_dir / "realtime" / f"patents_{day_compact}.json",
            base_dir / "long_term_archive" / f"patent_{day_compact}.json",
        ]
        found = next((p for p in candidates if p.exists()), None)

        if found is None:
            print(f"⚠️ {day_compact} 특허 raw 데이터가 없습니다 (0건으로 처리)")
            continue

        with open(found, "r", encoding="utf-8") as f:
            day_rows = json.load(f)
        print(f"📅 {day_compact}: {len(day_rows)}건 로드 ({found.name})")
        all_rows.extend(day_rows)

    return all_rows


def load_jsonl_dir(dir_path: Path) -> list[dict]:
    """Spark가 part-*.json(줄 단위 JSON)으로 저장한 디렉토리를 읽어 리스트로 반환한다."""
    rows = []
    for file_path in sorted(glob.glob(str(dir_path / "part-*.json"))):
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="주식 분야 모멘텀 + 특허 등록 건수를 합쳐 최종 hot score 산출")
    parser.add_argument("--target-date", required=True, help="YYYY-MM-DD (Airflow ds 형식)")
    args = parser.parse_args()

    target_date = args.target_date  # "2026-06-22" (주식 쪽 디렉토리 형식)

    base_dir = Path(__file__).resolve().parents[1]

    # 1. 주식 raw 데이터에서 종목명 -> 분야명 매핑 생성.
    # "이 회사가 어느 업종인가"는 거의 안 바뀌는 정보라서, target_date 하루치만 보면
    # 그날 수집분에 없는 상장사는 매칭 기회조차 없다. data/raw/stock/ 밑의 모든 날짜를
    # 합쳐서 매칭 후보를 최대한 넓힌다(load_patents_to_postgres.py와 동일 전략).
    stock_dir = base_dir / "data" / "raw" / "stock"
    stock_files = sorted(stock_dir.glob("*/trade_ranking.json"))
    if not stock_files:
        raise FileNotFoundError(f"주식 raw 데이터를 찾을 수 없습니다: {stock_dir}")

    name_to_sector: dict[str, str] = {}
    for stock_file in stock_files:
        with open(stock_file, "r", encoding="utf-8") as f:
            stock_rows = json.load(f)
        for row in stock_rows:
            normalized = normalize_name(row.get("stock_name"))
            if not normalized:
                continue
            candidate_sector = row.get("sector_name")
            existing_sector = name_to_sector.get(normalized)
            # 같은 종목이 여러 업종/날짜에 중복으로 걸렸을 때, 주요 6분야가 있으면 그걸 우선한다.
            if existing_sector is None or (
                candidate_sector in MAIN_SECTORS and existing_sector not in MAIN_SECTORS
            ):
                name_to_sector[normalized] = candidate_sector

    # 2. 특허 raw 데이터 로드 (대상일 포함 최근 PATENT_LOOKBACK_DAYS일치 합산)
    patent_rows = load_patent_rows_for_lookback(base_dir, target_date, PATENT_LOOKBACK_DAYS)

    # 3. 출원인명(applicantName) -> 종목명 매칭으로 분야별 특허 건수 집계
    patent_counts: dict[str, int] = defaultdict(int)
    unmatched = 0
    for patent in patent_rows:
        sector = match_sector(patent.get("applicantName"), name_to_sector)
        if sector:
            patent_counts[sector] += 1
        else:
            unmatched += 1

    print(f"📋 특허 {len(patent_rows)}건 중 분야 매칭 {len(patent_rows) - unmatched}건 / 미매칭 {unmatched}건")

    # 4. 분야별 모멘텀 점수(top_sectors) 로드
    sector_dir = base_dir / "data" / "processed" / "top_sectors" / target_date
    if not sector_dir.exists():
        raise FileNotFoundError(f"분야 모멘텀 데이터를 찾을 수 없습니다: {sector_dir}")

    sector_rows = load_jsonl_dir(sector_dir)

    # UI 6개 주요 분야로만 hot 분야 랭킹을 경쟁시킨다. 나머지 업종은 정규화 전에 제외
    # (포함시키면 min_max_normalize 기준 자체가 흔들려서 6개 사이의 상대 비교가 왜곡됨).
    sector_rows = [row for row in sector_rows if row["sector_name"] in MAIN_SECTORS]

    # 5. 최종 hot score 산출: 모멘텀/특허 건수를 각각 0~100으로 정규화한 뒤 가중합
    for row in sector_rows:
        row["patent_count"] = patent_counts.get(row["sector_name"], 0)

    momentum_norms = log_min_max_normalize([row["hot_score"] for row in sector_rows])
    patent_norms = log_min_max_normalize([row["patent_count"] for row in sector_rows])

    results = []
    for row, momentum_norm, patent_norm in zip(sector_rows, momentum_norms, patent_norms):
        final_hot_score = round(
            MOMENTUM_WEIGHT * momentum_norm + PATENT_WEIGHT * patent_norm, 2
        )
        results.append({
            **row,
            "momentum_norm": momentum_norm,
            "patent_norm": patent_norm,
            "final_hot_score": final_hot_score,
        })

    results.sort(key=lambda r: r["final_hot_score"], reverse=True)

    # 6. 최종 결과 저장
    output_dir = base_dir / "data" / "processed" / "final_hot_sectors" / target_date
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "final_hot_sectors.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"✅ 최종 분야 hot score {len(results)}건 저장 완료 -> {output_file}")


if __name__ == "__main__":
    main()
