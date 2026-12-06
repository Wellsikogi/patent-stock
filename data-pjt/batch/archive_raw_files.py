from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


SEOUL_TZ = ZoneInfo("Asia/Seoul")


def parse_args() -> argparse.Namespace:
    """원본 파일과 아카이브 경로를 선택하기 위한 CLI 인자를 파싱한다."""
    parser = argparse.ArgumentParser(description="Archive daily raw patent file")
    parser.add_argument("--target-date", help="Date in YYYYMMDD. Default is yesterday (Asia/Seoul)")
    parser.add_argument("--source-file", default=None, help="Source raw file path")
    parser.add_argument("--archive-dir", default=None, help="Archive directory path")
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


def main() -> None:
    """처리가 끝난 일일 원본 JSON 파일을 장기 보관 경로로 이동한다."""
    args = parse_args()
    base_dir = resolve_base_dir()
    target_date = resolve_target_date(args.target_date)

    source_file = Path(args.source_file) if args.source_file else base_dir / "realtime" / f"patents_{target_date}.json"
    archive_dir = Path(args.archive_dir) if args.archive_dir else base_dir / "long_term_archive"
    archive_dir.mkdir(parents=True, exist_ok=True)

    destination_file = archive_dir / f"patent_{target_date}.json"

    if not source_file.exists():
        raise FileNotFoundError(f"Raw source file not found: {source_file}")

    if destination_file.exists():
        destination_file.unlink()

    shutil.move(str(source_file), str(destination_file))

    print(
        json.dumps(
            {
                "target_date": target_date,
                "source": str(source_file),
                "destination": str(destination_file),
                "status": "moved",
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
