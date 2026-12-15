from datetime import date

from pydantic import BaseModel

from app.schemas.common import DecimalStr


class CashflowOut(BaseModel):
    base_currency: str
    monthly_income: DecimalStr
    monthly_outflow: DecimalStr
    monthly_surplus: DecimalStr
    savings: DecimalStr
    runway_months: DecimalStr | None
    upcoming_90d_total: DecimalStr
    one_time_next_12m: DecimalStr


class CalendarItemOut(BaseModel):
    obligation_id: str
    label: str
    category: str
    due_date: date
    amount: DecimalStr
    currency: str
    amount_inr: DecimalStr
    direction: str


class CalendarMonthOut(BaseModel):
    month: str
    total_inr: DecimalStr
    total_base: DecimalStr
    by_direction_inr: dict[str, DecimalStr]
    items: list[CalendarItemOut]


class ExposureOut(BaseModel):
    currency: str
    amount_foreign_12m: DecimalStr
    amount_inr_12m: DecimalStr
    rate: DecimalStr | None


class FlowOut(BaseModel):
    currency: str
    outbound_inr_12m: DecimalStr
    inbound_inr_12m: DecimalStr


class LrsOut(BaseModel):
    used_usd: DecimalStr
    limit_usd: DecimalStr
    headroom_usd: DecimalStr
    rule_id: str


class OverviewResponse(BaseModel):
    as_of: date
    base_currency: str
    simulated: bool
    rates: dict[str, DecimalStr]
    cashflow: CashflowOut
    calendar: list[CalendarMonthOut]
    upcoming: list[CalendarItemOut]
    exposure: list[ExposureOut]
    flows: list[FlowOut]
    lrs: LrsOut
