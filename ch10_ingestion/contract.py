"""ch10_ingestion/contract.py: the typed record."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Tier = Literal["Silver", "Gold", "Platinum"]


class Contract(BaseModel):
    contract_id: str = Field(pattern=r"^CT-\d{5}$")
    customer_id: int
    service_tier: Tier
    sla_response_hours: int = Field(gt=0, le=72)
    uptime_pct: float = Field(ge=90.0, le=100.0)
    renewal_date: date
    annual_fee_usd: int = Field(gt=0)
    auto_renew: bool
    notice_days: int = Field(ge=0, le=365)

    @field_validator("renewal_date")
    @classmethod
    def plausible(cls, d: date) -> date:
        if not date(2025, 1, 1) <= d <= date(2030, 12, 31):
            raise ValueError(f"renewal date {d} is outside 2025-2030")
        return d
