from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import DecimalStr


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    language: str
    notify_obligations: bool
    notify_fx: bool
    notify_documents: bool
    fx_alert_threshold_pct: DecimalStr
    reminder_lead_days: int


class SettingsPatch(BaseModel):
    language: Literal["en", "hi"] | None = None
    notify_obligations: bool | None = None
    notify_fx: bool | None = None
    notify_documents: bool | None = None
    fx_alert_threshold_pct: Decimal | None = Field(default=None, ge=Decimal("0.1"), le=20)
    reminder_lead_days: int | None = Field(default=None, ge=1, le=60)


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str
    text_version: str
    payload: dict[str, Any]
    created_at: datetime
