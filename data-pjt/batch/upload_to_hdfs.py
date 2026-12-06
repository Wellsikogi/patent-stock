from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from hdfs import InsecureClient


SEOUL_TZ = ZoneInfo("Asia/Seoul")
DEFAULT_WEBHDFS_URL = "http://namenode:9870"


def parse_args() -> argparse.Namespace:
    """업로드할 원본 파일과 HDFS 적재 위치를 선택하기 위한 CLI 인자를 파싱한다."""
    parser = argparse.ArgumentParser(description="Upload a local raw file to the HDFS landing zone via WebHDFS")
    parser.add_argument("--target-date", help="Date in YYYYMMDD. Default is yesterday (Asia/Seoul)")
    parser.add_argument("--source-file", required=True, help="Local source file path")
    parser.add_argument("--hdfs-source", required=True, help="Logical source name used in the HDFS path, e.g. patent")
    parser.add_argument("--webhdfs-url", default=DEFAULT_WEBHDFS_URL, help="WebHDFS base URL")
    return parser.parse_args()


def resolve_target_date(raw_date: str | None) -> str:
    """입력 날짜를 검증하거나 Asia/Seoul 기준 대상 날짜(YYYYMMDD)를 계산한다."""
    if raw_date:
        datetime.strptime(raw_date, "%Y%m%d")
        return raw_date
    return (datetime.now(SEOUL_TZ) - timedelta(days=1)).strftime("%Y%m%d")


def main() -> None:
    """로컬 원본 파일을 날짜 파티션된 HDFS 랜딩 존 경로로 업로드한다."""
    args = parse_args()
    target_date = resolve_target_date(args.target_date)
    source_file = Path(args.source_file)

    if not source_file.exists():
        raise FileNotFoundError(f"Source file not found: {source_file}")

    dt = f"{target_date[0:4]}-{target_date[4:6]}-{target_date[6:8]}"
    hdfs_dir = f"/raw/{args.hdfs_source}/dt={dt}"

    client = InsecureClient(args.webhdfs_url, user="root")

    if source_file.is_dir():
        # client.upload()는 hdfs_path가 이미 존재하는 디렉토리면 그 안에 local
        # 디렉토리명으로 한 번 더 감싸 넣으므로, 평탄하게 올리려면 먼저 비워야 한다.
        hdfs_path = hdfs_dir
        if client.status(hdfs_path, strict=False):
            client.delete(hdfs_path, recursive=True)
        client.upload(hdfs_path, str(source_file))
    else:
        hdfs_path = f"{hdfs_dir}/{source_file.name}"
        client.makedirs(hdfs_dir)
        client.upload(hdfs_path, str(source_file), overwrite=True)

    print(
        json.dumps(
            {
                "target_date": target_date,
                "source": str(source_file),
                "hdfs_path": hdfs_path,
                "status": "uploaded",
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
