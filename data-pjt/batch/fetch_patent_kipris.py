from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

import requests
import xmltodict

load_dotenv(override=True)
SEOUL_TZ = ZoneInfo("Asia/Seoul")


def parse_args() -> argparse.Namespace:
    """대상 날짜와 출력 경로에 대한 CLI 인자를 파싱한다."""
    parser = argparse.ArgumentParser(description="Fetch daily patent data from KIPRIS API")
    parser.add_argument("--target-date", help="Date in YYYYMMDD. Default is yesterday (Asia/Seoul)")
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for realtime raw files (default: <data-pjt>/realtime)",
    )
    return parser.parse_args()


def resolve_base_dir() -> Path:
    """현재 스크립트 위치를 기준으로 data-pjt 기본 경로를 반환한다."""
    return Path(__file__).resolve().parents[1]


def resolve_target_date(raw_date: str | None) -> str:
    """입력 날짜를 검증하거나 Asia/Seoul 기준 대상 날짜(YYYYMMDD)를 계산한다."""
    if raw_date:
        datetime.strptime(raw_date, "%Y%m%d")
        return raw_date
    return (datetime.now(SEOUL_TZ) - timedelta(days=1)).strftime("%Y%m%d")


def load_fallback_sample(base_dir: Path) -> List[Dict[str, Any]]:
    """API 인증 정보가 없을 때 사용할 로컬 샘플 데이터를 불러온다."""
    sample_file = base_dir / "test-data" / "patents_sample.json"
    if sample_file.exists():
        with sample_file.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
            if isinstance(data, list):
                return data
    return []


DOCS_PER_PAGE = 100


def _fetch_page(
    endpoint: str, access_key: str, target_date: str, start: int
) -> tuple[List[Dict[str, Any]], int]:
    """단일 페이지를 요청해 (items, total_count)를 반환한다."""
    params = {
        "ServiceKey": access_key,
        "registerDate": target_date,
        "numOfRows": str(DOCS_PER_PAGE),
        "pageNo": str(start),
    }
    try:
        response = requests.get(endpoint, params=params, timeout=30)
        response.raise_for_status()
        payload = xmltodict.parse(response.text)
    except requests.exceptions.RequestException as e:
        print(f"API 요청 실패 (start={start}): {e}")
        return [], 0
    except Exception as e:
        print(f"XML 파싱 실패 (start={start}): {e}")
        return [], 0

    try:
        body = payload.get("response", {}).get("body", {})
        total_count = int(body.get("totalCount") or 0)
        items_container = body.get("items") or {}
        items = items_container.get("item", [])
        if isinstance(items, dict):
            items = [items]
        elif not isinstance(items, list):
            items = []
        return items, total_count
    except Exception as e:
        print(f"데이터 추출 중 에러 발생 (start={start}): {e}")
        return [], 0


def fetch_from_kipris(target_date: str) -> List[Dict[str, Any]]:
    """KIPRIS API에서 특허 데이터를 페이지네이션하여 전량 수집한다."""
    endpoint = os.getenv("KIPRIS_OPEN_API_URL", "").strip()
    access_key = os.getenv("KIPRIS_ACCESS_KEY", "").strip()

    if not endpoint or not access_key:
        print("경고: KIPRIS API 엔드포인트 또는 인증키가 없습니다.")
        return []

    all_records: List[Dict[str, Any]] = []
    page = 1

    while True:
        items, total_count = _fetch_page(endpoint, access_key, target_date, page)
        if not items:
            break
        all_records.extend(items)
        print(f"[{target_date}] 페이지 {page} / {len(items)}건 수집 (누계 {len(all_records)}/{total_count}건)")
        if len(all_records) >= total_count or len(items) < DOCS_PER_PAGE:
            break
        page += 1

    return all_records


def main() -> None:
    """일일 특허 데이터를 수집해 realtime 저장소에 JSON 파일로 기록한다."""
    args = parse_args()
    base_dir = resolve_base_dir()
    target_date = resolve_target_date(args.target_date)

    output_dir = Path(args.output_dir) if args.output_dir else base_dir / "realtime"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"patents_{target_date}.json"

    records = fetch_from_kipris(target_date)
    if not records:
        records = load_fallback_sample(base_dir)

    with output_file.open("w", encoding="utf-8") as fp:
        json.dump(records, fp, ensure_ascii=False, indent=2)

    print(
        json.dumps(
            {
                "target_date": target_date,
                "record_count": len(records),
                "output_file": str(output_file),
                "source": "kipris" if os.getenv("KIPRIS_OPEN_API_URL") and os.getenv("KIPRIS_ACCESS_KEY") else "fallback",
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
