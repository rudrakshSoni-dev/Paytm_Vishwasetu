"""FX data access. Rates come only from the fx_rates table (seeded with simulated data)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from app.core.corridors import CURRENCIES
from app.fx.rates import InMemoryRateProvider, RateProvider

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

__all__ = [
    "InMemoryRateProvider",
    "LatestRate",
    "RateProvider",
    "RatesUnavailableError",
    "change_pct",
    "latest_rate",
    "latest_rates",
    "rate_provider",
    "series",
]


class RatesUnavailableError(RuntimeError):
    """No simulated rates found — run `uv run python -m app.seed`."""


@dataclass(frozen=True)
class LatestRate:
    currency: str
    date: date
    inr_per_unit: Decimal
    simulated: bool = True


async def latest_rate(db: AsyncSession, currency: str, as_of: date | None = None) -> LatestRate:
    from app.models import FxRate

    as_of = as_of or date.today()
    row = (
        await db.execute(
            select(FxRate.date, FxRate.inr_per_unit, FxRate.is_simulated)
            .where(FxRate.currency == currency.upper(), FxRate.date <= as_of)
            .order_by(FxRate.date.desc())
            .limit(1)
        )
    ).first()
    if row is None:
        raise RatesUnavailableError(f"No rates for {currency}")
    return LatestRate(currency.upper(), row.date, row.inr_per_unit, row.is_simulated)


async def latest_rates(db: AsyncSession, as_of: date | None = None) -> dict[str, LatestRate]:
    from app.models import FxRate

    as_of = as_of or date.today()
    latest = (
        select(FxRate.currency, func.max(FxRate.date).label("d"))
        .where(FxRate.date <= as_of)
        .group_by(FxRate.currency)
        .subquery()
    )
    rows = (
        await db.execute(
            select(FxRate.currency, FxRate.date, FxRate.inr_per_unit, FxRate.is_simulated).join(
                latest, (FxRate.currency == latest.c.currency) & (FxRate.date == latest.c.d)
            )
        )
    ).all()
    out = {r.currency: LatestRate(r.currency, r.date, r.inr_per_unit, r.is_simulated) for r in rows}
    missing = [c for c in CURRENCIES if c not in out]
    if missing:
        raise RatesUnavailableError(f"No rates for {', '.join(missing)}")
    return out


async def series(
    db: AsyncSession, currency: str, days: int, as_of: date | None = None
) -> list[tuple[date, Decimal]]:
    from app.models import FxRate

    as_of = as_of or date.today()
    start = as_of - timedelta(days=days - 1)
    rows = (
        await db.execute(
            select(FxRate.date, FxRate.inr_per_unit)
            .where(FxRate.currency == currency.upper(), FxRate.date >= start, FxRate.date <= as_of)
            .order_by(FxRate.date)
        )
    ).all()
    return [(r.date, r.inr_per_unit) for r in rows]


def change_pct(points: list[tuple[date, Decimal]]) -> Decimal:
    if len(points) < 2 or points[0][1] == 0:
        return Decimal("0.00")
    first, last = points[0][1], points[-1][1]
    return ((last / first - 1) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


async def rate_provider(db: AsyncSession, as_of: date | None = None) -> InMemoryRateProvider:
    """Snapshot of the latest simulated rates, ready for the finance engine."""
    rates = await latest_rates(db, as_of)
    return InMemoryRateProvider({c: r.inr_per_unit for c, r in rates.items()})
