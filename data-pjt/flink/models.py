from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TickEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    data_type: Literal["tick"] = "tick"
    company_id: int = Field(gt=0)
    ts: datetime
    price: Decimal = Field(gt=0)
    volume: int = Field(ge=0)
    bid_ask_price: Decimal = Field(gt=0)

    @field_validator("company_id", mode="before")
    @classmethod
    def normalize_company_id(cls, value: int) -> int:
        if value is None:
            raise ValueError("company_id is required")
        return int(value)
