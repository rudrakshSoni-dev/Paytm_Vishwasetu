from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.core.corridors import CURRENCIES
from app.schemas.common import SIMULATED_DISCLAIMER, DecimalStr


class CityOut(BaseModel):
    name: str
    lat: float
    lng: float


class CorridorOut(BaseModel):
    currency: str
    country: str
    country_name: str
    hub: CityOut
    rate: DecimalStr = Field(description="INR per 1 unit of currency (simulated)")
    as_of: date
    change_30d_pct: DecimalStr
    sparkline: list[DecimalStr] = Field(description="Last 30 daily rates, oldest first")
    simulated: bool = True


class CorridorsResponse(BaseModel):
    origins: list[CityOut]
    corridors: list[CorridorOut]
    simulated: bool = True
    disclaimer: str = SIMULATED_DISCLAIMER


class RatePointOut(BaseModel):
    date: date
    rate: DecimalStr


class RateSeriesResponse(BaseModel):
    currency: str
    points: list[RatePointOut]
    change_pct: DecimalStr
    simulated: bool = True
    disclaimer: str = SIMULATED_DISCLAIMER


class ScenarioRequest(BaseModel):
    currency: str
    amount_foreign: Decimal = Field(gt=0, le=Decimal("10000000"))
    horizon_days: int = Field(default=90, ge=1, le=365)
    shock_pct: Decimal | None = Field(default=None, ge=-25, le=25)

    @field_validator("currency")
    @classmethod
    def _supported(cls, v: str) -> str:
        v = v.upper()
        if v not in CURRENCIES:
            raise ValueError(f"currency must be one of {', '.join(CURRENCIES)}")
        return v


class ShockOut(BaseModel):
    shock_pct: DecimalStr
    shocked_rate: DecimalStr
    shocked_inr: DecimalStr
    delta_inr: DecimalStr


class BandPointOut(BaseModel):
    day: int
    p5: DecimalStr
    p25: DecimalStr
    p50: DecimalStr
    p75: DecimalStr
    p95: DecimalStr


class InrRangeOut(BaseModel):
    """INR cost of amount_foreign at the horizon under each percentile rate."""

    p5: DecimalStr
    p50: DecimalStr
    p95: DecimalStr


class ReplayOut(BaseModel):
    horizon_days: int
    window_days: int
    worst_pct: DecimalStr
    best_pct: DecimalStr
    median_pct: DecimalStr


class ScenarioResponse(BaseModel):
    currency: str
    amount_foreign: DecimalStr
    spot: DecimalStr
    as_of: date
    base_inr: DecimalStr
    shock: ShockOut | None
    bands: list[BandPointOut]
    inr_at_horizon: InrRangeOut
    replay: ReplayOut
    simulated: bool = True
    disclaimer: str = SIMULATED_DISCLAIMER
