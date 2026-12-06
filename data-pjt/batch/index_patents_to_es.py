"""
long_term_archive/patent_YYYYMMDD.json → Elasticsearch `patents` 인덱스에 적재.

실행 예시:
  python batch/index_patents_to_es.py --target-date 20260622
  python batch/index_patents_to_es.py  # 전날 날짜 자동 사용
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from elasticsearch import Elasticsearch, helpers

load_dotenv()

SEOUL_TZ = ZoneInfo("Asia/Seoul")
ES_HOST = os.getenv("ES_HOST", "localhost")
ES_PORT = int(os.getenv("ES_PORT", "9200"))
INDEX_NAME = "patents"

INDEX_MAPPING = {
    "settings": {
        "analysis": {
            "analyzer": {
                "korean": {
                    "type": "custom",
                    "tokenizer": "nori_tokenizer",
                    "filter": ["lowercase"],
                }
            }
        }
    },
    "mappings": {
        "properties": {
            "applicationNumber": {"type": "keyword"},
            "inventionTitle":    {"type": "text", "analyzer": "korean"},
            "astrtCont":         {"type": "text", "analyzer": "korean"},
            "applicantName":     {"type": "keyword"},
            "registerDate":      {"type": "keyword"},
            "ipcNumber":         {"type": "keyword"},
            "openDate":          {"type": "keyword"},
        }
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-date", help="YYYYMMDD. 기본값: 전날(Asia/Seoul)")
    return parser.parse_args()


def resolve_target_date(raw: str | None) -> str:
    if raw:
        datetime.strptime(raw, "%Y%m%d")
        return raw
    return (datetime.now(SEOUL_TZ) - timedelta(days=1)).strftime("%Y%m%d")


def ensure_index(es: Elasticsearch) -> None:
    if not es.indices.exists(index=INDEX_NAME):
        es.indices.create(index=INDEX_NAME, body=INDEX_MAPPING)
        print(f"인덱스 생성: {INDEX_NAME}")


def load_patents(target_date: str) -> list[dict]:
    base = Path(__file__).resolve().parents[1]
    path = base / "long_term_archive" / f"patent_{target_date}.json"
    if not path.exists():
        print(f"파일 없음: {path}")
        return []
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def build_actions(patents: list[dict]) -> list[dict]:
    return [
        {
            "_index": INDEX_NAME,
            "_id": p.get("applicationNumber"),
            "_source": {
                "applicationNumber": p.get("applicationNumber", ""),
                "inventionTitle":    p.get("inventionTitle", ""),
                "astrtCont":         p.get("astrtCont", ""),
                "applicantName":     p.get("applicantName", ""),
                "registerDate":      p.get("registerDate", ""),
                "ipcNumber":         p.get("ipcNumber", ""),
                "openDate":          p.get("openDate", ""),
            },
        }
        for p in patents
        if p.get("applicationNumber")
    ]


def main() -> None:
    args = parse_args()
    target_date = resolve_target_date(args.target_date)

    patents = load_patents(target_date)
    if not patents:
        print(f"[{target_date}] 인덱싱할 특허 없음")
        return

    es = Elasticsearch(f"http://{ES_HOST}:{ES_PORT}")
    ensure_index(es)

    actions = build_actions(patents)
    success, failed = helpers.bulk(es, actions, raise_on_error=False)
    print(f"[{target_date}] ES 인덱싱 완료 — 성공: {success}, 실패: {len(failed)}")


if __name__ == "__main__":
    main()
