from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import ValidationError

try:
    from .models import TickEvent
except ImportError:
    from models import TickEvent


def parse_json_message(raw: str) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _build_ticker_company_map() -> Dict[str, int]:
    # Format: TICKER_COMPANY_MAP="005930:1,000660:2"
    raw = os.getenv("TICKER_COMPANY_MAP", "")
    mapping: Dict[str, int] = {}
    if not raw:
        return mapping

    for pair in raw.split(","):
        item = pair.strip()
        if not item or ":" not in item:
            continue
        ticker, company_id = item.split(":", 1)
        ticker = ticker.strip()
        company_id = company_id.strip()
        if not ticker or not company_id:
            continue
        try:
            mapping[ticker] = int(company_id)
        except ValueError:
            continue
    return mapping


def normalize_tick_payload(
    payload: Dict[str, Any],
    ticker_map: Optional[Dict[str, int]] = None,
) -> Optional[Dict[str, Any]]:
    # Case 1: already canonical payload
    if "company_id" in payload and "ts" in payload and "bid_ask_price" in payload:
        normalized = dict(payload)
        normalized.setdefault("data_type", "tick")
        return normalized

    # Case 2: collector test-topic payload
    # Example: {"ticker":"005930","price":70000,"change":100,"volume":12345,"trade_time":"093015"}
    ticker = str(payload.get("ticker", "")).strip()
    trade_time = str(payload.get("trade_time", "")).strip()
    if not ticker or len(trade_time) != 6 or not trade_time.isdigit():
        return None

    # ticker_map이 비어 있으면 env var 매핑으로 폴백합니다.
    mapping = ticker_map or _build_ticker_company_map()
    company_id = mapping.get(ticker)
    if company_id is None:
        return None

    today = datetime.now().date()
    ts = datetime.strptime(
        f"{today.isoformat()} {trade_time}",
        "%Y-%m-%d %H%M%S",
    )

    price = payload.get("price")
    volume = payload.get("volume")
    if price is None or volume is None:
        return None

    return {
        "data_type": "tick",
        "company_id": company_id,
        "ts": ts,
        "price": price,
        "volume": volume,
        # test-topic payload has no bid/ask field; use trade price as fallback.
        "bid_ask_price": payload.get("bid_ask_price", price),
    }


def validate_stock_event(payload: Dict[str, Any]) -> Optional[TickEvent]:
    try:
        return TickEvent.model_validate(payload)
    except ValidationError:
        return None


def to_tick_row(event: TickEvent) -> Dict[str, Any]:
    return {
        "company_id": event.company_id,
        "ts": event.ts,
        "price": event.price,
        "volume": event.volume,
        "bid_ask_price": event.bid_ask_price,
    }
