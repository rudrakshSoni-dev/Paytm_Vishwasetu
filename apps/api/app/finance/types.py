"""Value types for the deterministic finance engine. All money is Decimal."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any


class Frequency(StrEnum):
    ONE_TIME = "one_time"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    SEMESTER = "semester"  # every 6 months
    ANNUAL = "annual"


class Direction(StrEnum):
    INDIA_TO_ABROAD = "india_to_abroad"  # e.g. tuition paid from India
    ABROAD_TO_INDIA = "abroad_to_india"  # e.g. NRI family support
    ABROAD_LOCAL = "abroad_local"  # rent abroad, paid in local currency
    INDIA_LOCAL = "india_local"  # EMI / SIP / property tax in India


class Purpose(StrEnum):
    EDUCATION_LOAN = "education_loan"  # education financed by a loan from a specified institution
    EDUCATION = "education"  # self-funded education
    MEDICAL = "medical"
    OVERSEAS_TOUR = "overseas_tour"
    FAMILY_MAINTENANCE = "family_maintenance"
    GIFT = "gift"
    INVESTMENT = "investment"
    OTHER = "other"


class Scheme(StrEnum):
    LRS = "lrs"  # resident individual remitting abroad
    NRO_REPATRIATION = "nro_repatriation"  # NRI moving NRO balances abroad
    INBOUND = "inbound"  # money arriving in India


@dataclass(frozen=True)
class ObligationInput:
    id: str
    label: str
    category: str
    amount: Decimal
    currency: str
    frequency: Frequency
    next_due_date: date
    direction: Direction
    end_date: date | None = None


@dataclass(frozen=True)
class IncomeInput:
    label: str
    amount: Decimal
    currency: str
    frequency: Frequency
    location: str = "abroad"


@dataclass(frozen=True)
class CalendarItem:
    obligation_id: str
    label: str
    category: str
    due_date: date
    amount: Decimal
    currency: str
    amount_inr: Decimal
    direction: Direction


@dataclass
class CalendarMonth:
    month: str  # YYYY-MM
    total_inr: Decimal
    total_base: Decimal
    by_direction_inr: dict[str, Decimal]
    items: list[CalendarItem] = field(default_factory=list)


@dataclass(frozen=True)
class CashflowSummary:
    base_currency: str
    monthly_income: Decimal
    monthly_outflow: Decimal
    monthly_surplus: Decimal
    savings: Decimal
    runway_months: Decimal | None  # None = surplus is non-negative (savings not being drawn down)
    upcoming_90d_total: Decimal
    one_time_next_12m: Decimal


@dataclass(frozen=True)
class AmortisationRow:
    month: int
    payment: Decimal
    interest: Decimal
    principal: Decimal
    balance: Decimal


@dataclass(frozen=True)
class GstSlab:
    upto_inr: Decimal | None  # None = no upper bound
    base_value_inr: Decimal
    rate_pct: Decimal
    over_inr: Decimal
    min_value_inr: Decimal | None = None
    max_value_inr: Decimal | None = None


@dataclass(frozen=True)
class RemittanceRuleParams:
    """Parameters lifted from regulatory_rules rows. Nothing in the engine hard-codes these."""

    lrs_limit_usd: Decimal
    nro_repatriation_limit_usd: Decimal
    tcs_threshold_inr: Decimal
    tcs_rates_pct: dict[str, Decimal]  # keyed by Purpose value; "other" is the fallback
    tcs_no_threshold_purposes: frozenset[str]
    gst_rate_pct: Decimal
    gst_slabs: tuple[GstSlab, ...]
    rule_ids: dict[str, str]  # logical name -> regulatory_rules.id


@dataclass(frozen=True)
class QuoteLine:
    key: str
    label: str
    amount_inr: Decimal
    rule_id: str | None = None


@dataclass(frozen=True)
class RemittanceQuote:
    currency: str
    amount_foreign: Decimal
    scheme: Scheme
    purpose: Purpose
    mid_rate: Decimal
    applied_rate: Decimal
    spread_bps: Decimal
    converted_inr: Decimal  # amount_foreign at the applied rate
    markup_inr: Decimal
    fee_inr: Decimal
    gst_inr: Decimal
    tcs_inr: Decimal
    total_inr: Decimal
    effective_rate: Decimal  # total INR (excl. creditable TCS) per foreign unit
    tcs_creditable: bool
    limit_usd: Decimal | None
    used_usd_before: Decimal
    amount_usd: Decimal
    headroom_usd_after: Decimal | None
    within_limit: bool
    lines: list[QuoteLine]
    warnings: list[str]
    rule_ids: list[str]
    simulated: bool = True

    def as_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)
