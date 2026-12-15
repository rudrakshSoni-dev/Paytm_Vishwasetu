from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.finance.types import Purpose
from app.payments.state import DISCLAIMER, PARTNER
from app.schemas.common import DecimalStr

ForeignCurrency = Literal["USD", "GBP", "CAD", "AUD", "AED", "EUR"]
PaymentDirection = Literal["india_to_abroad", "abroad_to_india"]


class QuoteRequest(BaseModel):
    obligation_id: UUID | None = None
    currency: ForeignCurrency
    amount_foreign: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    direction: PaymentDirection
    purpose: Purpose | None = None
    spread_bps: int | None = Field(default=None, ge=0, le=500)


class QuoteLineOut(BaseModel):
    key: str
    label: str
    amount_inr: DecimalStr
    rule_id: str | None = None


class LimitOut(BaseModel):
    limit_usd: DecimalStr | None
    used_usd_before: DecimalStr
    amount_usd: DecimalStr
    headroom_usd_after: DecimalStr | None
    within_limit: bool


class QuoteOut(BaseModel):
    currency: str
    amount_foreign: DecimalStr
    mid_rate: DecimalStr
    applied_rate: DecimalStr
    effective_rate: DecimalStr
    spread_bps: DecimalStr
    converted_inr: DecimalStr
    markup_inr: DecimalStr
    fee_inr: DecimalStr
    gst_inr: DecimalStr
    tcs_inr: DecimalStr
    tcs_creditable: bool
    total_inr: DecimalStr
    lines: list[QuoteLineOut]
    limit: LimitOut
    warnings: list[str]
    rule_ids: list[str]
    scheme: str
    purpose: str
    rate_as_of: str
    simulated: Literal[True] = True
    disclaimer: str = DISCLAIMER


class ChecklistItemOut(BaseModel):
    id: str
    label: str
    status: Literal["ok", "warning", "action_required"]
    detail: str
    rule_id: str | None
    blocking: bool = False


class ComplianceOut(BaseModel):
    items: list[ChecklistItemOut]
    blocking: bool


class PaymentEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    note: str | None
    created_at: datetime


class IntentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    obligation_id: UUID | None
    purpose: str
    direction: str
    currency: str
    amount_foreign: DecimalStr
    amount_inr: DecimalStr | None
    quote: dict[str, Any] | None
    compliance: dict[str, Any] | None
    status: str
    simulated: bool
    partner: str = PARTNER
    consent_id: UUID | None
    created_at: datetime
    updated_at: datetime
    events: list[PaymentEventOut] | None = None
    disclaimer: str = DISCLAIMER


class ConsentRequest(BaseModel):
    accepted: Literal[True]
    text_version: str = Field(min_length=1, max_length=20)
