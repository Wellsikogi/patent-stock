from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from elasticsearch import Elasticsearch, NotFoundError, ConnectionError as ESConnectionError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from openai import OpenAI


# ── 공통 유틸 ──────────────────────────────────────────────

def _data_pjt_root() -> Path:
    return Path(settings.DATA_PJT_ROOT)


def _load_latest_patents() -> list[dict]:
    archive_dir = _data_pjt_root() / "long_term_archive"
    for f_path in sorted(archive_dir.glob("patent_*.json"), reverse=True):
        with f_path.open(encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data:
            return data
    return []


def _normalize_patent(item: dict, idx: int) -> dict:
    return {
        "id": item.get("applicationNumber", str(idx)),
        "title": item.get("inventionTitle", ""),
        "company": item.get("applicantName", ""),
        "registerDate": item.get("registerDate", ""),
        "ipcNumber": item.get("ipcNumber", ""),
        "abstract": item.get("astrtCont", ""),
    }


# ── 특허 목록 API ──────────────────────────────────────────

class PatentListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        patents = _load_latest_patents()
        keyword = request.query_params.get("keyword", "").strip()
        category = request.query_params.get("category", "").strip()

        result = [_normalize_patent(p, i) for i, p in enumerate(patents)]

        if keyword:
            kw = keyword.lower()
            result = [
                p for p in result
                if kw in p["title"].lower() or kw in p["abstract"].lower()
            ]
        if category:
            result = [p for p in result if category in p.get("ipcNumber", "")]

        return Response(result)


# ── 챗봇 API ───────────────────────────────────────────────

def _es_client() -> Elasticsearch:
    return Elasticsearch(f"http://{settings.ES_HOST}:{settings.ES_PORT}")


def _search_patents_es(message: str, size: int = 5) -> list[dict]:
    """ES multi_match 검색. 연결 실패 시 빈 리스트 반환."""
    try:
        es = _es_client()
        res = es.search(
            index="patents",
            query={
                "multi_match": {
                    "query": message,
                    "fields": ["inventionTitle^2", "astrtCont"],
                }
            },
            size=size,
        )
        return [hit["_source"] for hit in res["hits"]["hits"]]
    except (ESConnectionError, NotFoundError):
        return []
    except Exception:
        return []


def _fallback_search(message: str, size: int = 5) -> list[dict]:
    """ES 미연결 시 JSON 파일 키워드 검색으로 fallback."""
    archive_dir = Path(settings.DATA_PJT_ROOT) / "long_term_archive"
    patents: list[dict] = []
    for f_path in sorted(archive_dir.glob("patent_*.json"), reverse=True):
        with f_path.open(encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data:
            patents = data
            break

    if not patents:
        return []

    words = message.replace(",", " ").split()
    scored = []
    for p in patents:
        text = (p.get("inventionTitle", "") + " " + p.get("astrtCont", "")).lower()
        score = sum(1 for w in words if w.lower() in text)
        if score > 0:
            scored.append((score, p))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in scored[:size]]


class ChatView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        message = request.data.get("message", "").strip()
        if not message:
            return Response({"error": "message 필드가 필요합니다."}, status=400)

        if not settings.GMS_KEY:
            return Response({"error": "GMS API 키가 설정되지 않았습니다."}, status=503)

        # ES 검색 → ES 미연결 시 JSON fallback
        top_patents = _search_patents_es(message)
        if not top_patents:
            top_patents = _fallback_search(message)

        # 컨텍스트 구성
        if top_patents:
            context_lines = []
            for i, p in enumerate(top_patents, 1):
                context_lines.append(
                    f"{i}. [{p.get('inventionTitle', '')}] "
                    f"출원인: {p.get('applicantName', '')} / "
                    f"등록일: {p.get('registerDate', '')} / "
                    f"IPC: {p.get('ipcNumber', '')} / "
                    f"초록: {p.get('astrtCont', '')[:200]}"
                )
            context = "\n".join(context_lines)
            system_prompt = (
                "당신은 특허 기반 투자 분석 AI입니다. "
                "아래 특허 데이터를 참고하여 투자자에게 유용한 인사이트를 한국어로 답변하세요.\n\n"
                f"[참고 특허 데이터]\n{context}"
            )
        else:
            system_prompt = (
                "당신은 특허 기반 투자 분석 AI입니다. "
                "관련 특허 데이터가 없지만 일반적인 기술 트렌드 관점에서 한국어로 답변하세요."
            )

        # GMS API 호출
        try:
            client = OpenAI(api_key=settings.GMS_KEY, base_url=settings.GMS_BASE_URL)
            completion = client.chat.completions.create(
                model=settings.GMS_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": message},
                ],
                max_tokens=1024,
                temperature=0.3,
            )
            reply = completion.choices[0].message.content
        except Exception as e:
            return Response({"error": f"LLM 호출 실패: {e}"}, status=502)

        sources = [
            {
                "title": p.get("inventionTitle", ""),
                "company": p.get("applicantName", ""),
                "registerDate": p.get("registerDate", ""),
            }
            for p in top_patents
        ]
        return Response({"message": reply, "sources": sources})
