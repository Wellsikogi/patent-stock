"""KIS Open API 접근토큰 발급 + 캐싱.

토큰 자체는 보통 24시간(`expires_in`) 유효한데, 발급 API는 분당 1회로 제한돼 있다.
그래서 스크립트를 실행할 때마다(또는 같은 실행 안에서 여러 번) 새로 받지 않고,
파일에 캐시해서 만료 전까지는 그대로 재사용한다.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

CACHE_FILE = Path(__file__).resolve().parent.parent / ".kis_token_cache.json"

# 만료 시각 직전에 걸려서 요청이 실패하는 걸 피하기 위한 여유 버퍼
EXPIRY_BUFFER = timedelta(minutes=5)

# 토큰 자체는 24시간 유효하지만, 서버 쪽에서 더 일찍 무효화되는 경우(KIS 쪽 정책 변경,
# 토큰 강제 만료 등)에 대비해 6시간마다는 무조건 다시 발급받는다 — 실제 만료 시각과
# 무관하게 "캐시 나이"가 6시간을 넘으면 재발급.
MAX_CACHE_AGE = timedelta(hours=6)


def _load_cached_token() -> str | None:
    if not CACHE_FILE.exists():
        return None
    try:
        cached = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        expires_at = datetime.fromisoformat(cached["expires_at"])
        issued_at = datetime.fromisoformat(cached["issued_at"])
    except (json.JSONDecodeError, KeyError, ValueError):
        return None

    now = datetime.now()
    if now >= expires_at - EXPIRY_BUFFER:
        return None
    if now - issued_at >= MAX_CACHE_AGE:
        return None
    return cached["access_token"]


def _save_token_cache(access_token: str, expires_in_seconds: int) -> None:
    now = datetime.now()
    expires_at = now + timedelta(seconds=expires_in_seconds)
    CACHE_FILE.write_text(
        json.dumps({
            "access_token": access_token,
            "issued_at": now.isoformat(),
            "expires_at": expires_at.isoformat(),
        }),
        encoding="utf-8",
    )


def get_kis_access_token(force_refresh: bool = False) -> str:
    if not force_refresh:
        cached = _load_cached_token()
        if cached:
            return cached

    app_key = os.getenv("KIS_APP_KEY")
    app_secret = os.getenv("KIS_APP_SECRET")
    if not app_key or not app_secret:
        raise ValueError("KIS_APP_KEY 또는 KIS_APP_SECRET이 .env에 없습니다.")

    base_url = os.getenv("KIS_URL", "https://openapi.koreainvestment.com:9443")
    res = requests.post(
        f"{base_url}/oauth2/tokenP",
        headers={"content-type": "application/json"},
        data=json.dumps({"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret}),
        timeout=10,
    )
    res_data = res.json()
    if "access_token" not in res_data:
        raise RuntimeError(f"KIS 토큰 발급 실패: {res_data.get('error_description', '알 수 없는 오류')}")

    expires_in = int(res_data.get("expires_in", 86400))
    _save_token_cache(res_data["access_token"], expires_in)
    return res_data["access_token"]
