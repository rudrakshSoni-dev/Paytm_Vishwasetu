from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.finance.types import Direction, Frequency
from app.schemas.common import DecimalStr

Segment = Literal["student", "nri"]
Currency = Literal["INR", "USD", "GBP", "CAD", "AUD", "AED", "EUR"]
Country = Literal["US", "GB", "CA", "AU", "AE", "DE"]

OBLIGATION_CATEGORIES = (
    "tuition",
    "rent",
    "living",
    "insurance",
    "education_loan_emi",
    "home_loan_emi",
    "family_support",
    "sip",
    "property_tax",
    "utilities",
    "visa_fees",
    "other",
)
ObligationCategory = Literal[
    "tuition",
    "rent",
    "living",
    "insurance",
    "education_loan_emi",
    "home_loan_emi",
    "family_support",
    "sip",
    "property_tax",
    "utilities",
    "visa_fees",
    "other",
]
IncomeKind = Literal[
    "salary", "stipend", "part_time", "family_support", "scholarship", "rental", "interest", "other"
]


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str | None = None
    segment: Segment | None
    full_name: str | None
    residence_country: str | None
    residence_city: str | None
    base_currency: str | None
    home_city: str | None
    institution: str | None
    course: str | None
    course_start: date | None
    course_end: date | None
    funding_sources: list[str] | None
    employer: str | None
    visa_status: str | None
    has_nre: bool | None
    has_nro: bool | None
    india_days_this_fy: int | None
    savings_balance: DecimalStr | None
    savings_currency: str | None
    lrs_used_this_fy_usd: DecimalStr | None
    language: str
    onboarding_step: int
    onboarding_completed: bool


class ProfileUpdate(BaseModel):
    segment: Segment | None = None
    full_name: str | None = Field(default=None, max_length=120)
    residence_country: Country | None = None
    residence_city: str | None = Field(default=None, max_length=80)
    home_city: str | None = Field(default=None, max_length=80)
    institution: str | None = Field(default=None, max_length=160)
    course: str | None = Field(default=None, max_length=160)
    course_start: date | None = None
    course_end: date | None = None
    funding_sources: list[str] | None = None
    employer: str | None = Field(default=None, max_length=160)
    visa_status: str | None = Field(default=None, max_length=60)
    has_nre: bool | None = None
    has_nro: bool | None = None
    india_days_this_fy: int | None = Field(default=None, ge=0, le=366)
    savings_balance: Decimal | None = Field(default=None, ge=0)
    savings_currency: Currency | None = None
    lrs_used_this_fy_usd: Decimal | None = Field(default=None, ge=0)
    language: Literal["en", "hi"] | None = None
    onboarding_step: int | None = Field(default=None, ge=0, le=20)
    onboarding_completed: bool | None = None


class ObligationIn(BaseModel):
    label: str = Field(min_length=1, max_length=160)
    category: ObligationCategory
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: Currency
    frequency: Frequency
    next_due_date: date
    end_date: date | None = None
    direction: Direction
    payee: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=1000)


class ObligationPatch(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=160)
    category: ObligationCategory | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    currency: Currency | None = None
    frequency: Frequency | None = None
    next_due_date: date | None = None
    end_date: date | None = None
    direction: Direction | None = None
    payee: str | None = None
    notes: str | None = None
    active: bool | None = None


class ObligationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    label: str
    category: str
    amount: DecimalStr
    currency: str
    frequency: str
    next_due_date: date
    end_date: date | None
    direction: str
    payee: str | None
    source: str
    source_document_id: UUID | None
    active: bool
    notes: str | None
    created_at: datetime


class IncomeIn(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    kind: IncomeKind
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: Currency
    frequency: Frequency
    location: Literal["india", "abroad"]


class IncomeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    label: str
    kind: str
    amount: DecimalStr
    currency: str
    frequency: str
    location: str


class MeResponse(BaseModel):
    profile: ProfileOut
    obligations: list[ObligationOut]
    incomes: list[IncomeOut]
