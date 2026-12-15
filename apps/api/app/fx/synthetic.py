"""Deterministic synthetic INR exchange-rate data.

Every figure produced here is SIMULATED. The generator walks a fixed calendar
(EPOCH_START..EPOCH_END) with a per-currency seed, so the rate for a given date never changes
between calls or deployments.
The level is then scaled so the series passes through a realistic late-2026 anchor.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

import numpy as np

from app.core.corridors import CURRENCIES

EPOCH_START = date(2023, 1, 1)
EPOCH_END = date(2030, 12, 31)
ANCHOR_DATE = date(2026, 12, 1)
AED_PER_USD = Decimal("3.6725")

RATE_QUANT = Decimal("0.0001")


@dataclass(frozen=True)
class CurrencyModel:
    anchor: float  # INR per unit on ANCHOR_DATE
    annual_vol: float  # annualised log volatility
    annual_drift: float  # INR depreciation trend


MODELS: dict[str, CurrencyModel] = {
    "USD": CurrencyModel(anchor=89.20, annual_vol=0.045, annual_drift=0.030),
    "GBP": CurrencyModel(anchor=117.40, annual_vol=0.080, annual_drift=0.025),
    "EUR": CurrencyModel(anchor=102.10, annual_vol=0.070, annual_drift=0.025),
    "CAD": CurrencyModel(anchor=64.30, annual_vol=0.065, annual_drift=0.020),
    "AUD": CurrencyModel(anchor=58.40, annual_vol=0.090, annual_drift=0.015),
}


def _q(x: float | Decimal) -> Decimal:
    return Decimal(str(x)).quantize(RATE_QUANT, rounding=ROUND_HALF_UP)


def _seed(currency: str) -> int:
    return zlib.crc32(f"vishwasetu-fx-{currency}".encode())


def annual_vol(currency: str) -> float:
    currency = currency.upper()
    return MODELS["USD" if currency == "AED" else currency].annual_vol


@lru_cache(maxsize=8)
def _full_path(currency: str) -> np.ndarray:
    """INR-per-unit floats for every day from EPOCH_START to EPOCH_END inclusive."""
    if currency == "AED":
        return _full_path("USD") / float(AED_PER_USD)
    model = MODELS[currency]
    n = (EPOCH_END - EPOCH_START).days + 1
    rng = np.random.default_rng(_seed(currency))
    dt = 1.0 / 365.0
    shocks = rng.standard_normal(n - 1) * model.annual_vol * np.sqrt(dt)
    # Mild mean reversion around the drift trend keeps multi-year paths plausible.
    log_dev = np.zeros(n)
    kappa = 0.8
    for i in range(1, n):
        log_dev[i] = log_dev[i - 1] * (1 - kappa * dt) + shocks[i - 1]
    trend = model.annual_drift * np.arange(n) * dt
    log_path = trend + log_dev
    anchor_idx = (ANCHOR_DATE - EPOCH_START).days
    return model.anchor * np.exp(log_path - log_path[anchor_idx])


def _index(d: date) -> int:
    if not EPOCH_START <= d <= EPOCH_END:
        raise ValueError(f"Date {d} outside synthetic range {EPOCH_START}..{EPOCH_END}")
    return (d - EPOCH_START).days


@dataclass(frozen=True)
class RatePoint:
    date: date
    inr_per_unit: Decimal


@dataclass(frozen=True)
class FxSeries:
    currency: str
    points: list[RatePoint]
    simulated: bool = True


def rate_on(currency: str, d: date) -> Decimal:
    currency = _validate(currency)
    return _q(_full_path(currency)[_index(d)])


def generate_series(currency: str, end_date: date, days: int = 730) -> FxSeries:
    currency = _validate(currency)
    if days < 1:
        raise ValueError("days must be >= 1")
    start = end_date - timedelta(days=days - 1)
    path = _full_path(currency)
    i0, i1 = _index(start), _index(end_date)
    points = [RatePoint(start + timedelta(days=k), _q(v)) for k, v in enumerate(path[i0 : i1 + 1])]
    return FxSeries(currency=currency, points=points)


@dataclass(frozen=True)
class ShockResult:
    currency: str
    amount_foreign: Decimal
    spot: Decimal
    shock_pct: Decimal
    shocked_rate: Decimal
    base_inr: Decimal
    shocked_inr: Decimal
    delta_inr: Decimal
    simulated: bool = True


def shock_scenario(
    currency: str, amount_foreign: Decimal, spot: Decimal, shock_pct: Decimal
) -> ShockResult:
    """INR cost of `amount_foreign` if the rate moves by `shock_pct` percent (+ = rupee weakens)."""
    cent = Decimal("0.01")
    shocked_rate = _q(spot * (1 + shock_pct / 100))
    base_inr = (amount_foreign * spot).quantize(cent, rounding=ROUND_HALF_UP)
    shocked_inr = (amount_foreign * shocked_rate).quantize(cent, rounding=ROUND_HALF_UP)
    return ShockResult(
        currency=_validate(currency),
        amount_foreign=amount_foreign,
        spot=spot,
        shock_pct=shock_pct,
        shocked_rate=shocked_rate,
        base_inr=base_inr,
        shocked_inr=shocked_inr,
        delta_inr=shocked_inr - base_inr,
    )


@dataclass(frozen=True)
class BandPoint:
    day: int
    p5: Decimal
    p25: Decimal
    p50: Decimal
    p75: Decimal
    p95: Decimal


@dataclass(frozen=True)
class FxBands:
    currency: str
    spot: Decimal
    horizon_days: int
    n_paths: int
    points: list[BandPoint] = field(default_factory=list)
    simulated: bool = True


def monte_carlo_bands(
    currency: str, spot: Decimal, horizon_days: int, n_paths: int = 2000, seed: int | None = None
) -> FxBands:
    """Zero-drift GBM percentile bands for the INR rate over `horizon_days` (day 0 = spot)."""
    currency = _validate(currency)
    if not 1 <= horizon_days <= 730:
        raise ValueError("horizon_days must be between 1 and 730")
    if not 100 <= n_paths <= 20000:
        raise ValueError("n_paths must be between 100 and 20000")
    rng = np.random.default_rng(seed if seed is not None else _seed(currency) + horizon_days)
    sigma = annual_vol(currency) * np.sqrt(1.0 / 365.0)
    steps = rng.standard_normal((n_paths, horizon_days)) * sigma - 0.5 * sigma**2
    log_paths = np.concatenate([np.zeros((n_paths, 1)), np.cumsum(steps, axis=1)], axis=1)
    paths = float(spot) * np.exp(log_paths)
    pct = np.percentile(paths, [5, 25, 50, 75, 95], axis=0)
    points = [
        BandPoint(
            day, _q(pct[0, day]), _q(pct[1, day]), _q(pct[2, day]), _q(pct[3, day]), _q(pct[4, day])
        )
        for day in range(horizon_days + 1)
    ]
    return FxBands(
        currency=currency, spot=spot, horizon_days=horizon_days, n_paths=n_paths, points=points
    )


@dataclass(frozen=True)
class ReplayResult:
    currency: str
    horizon_days: int
    window_days: int
    samples: int
    worst_pct: Decimal  # largest rupee depreciation over the horizon (cost increase)
    best_pct: Decimal
    median_pct: Decimal
    simulated: bool = True


def historical_replay(
    currency: str, end_date: date, window_days: int = 365, horizon_days: int = 30
) -> ReplayResult:
    """Distribution of `horizon_days` % moves observed over the trailing synthetic window."""
    series = generate_series(currency, end_date, window_days + horizon_days)
    values = np.array([float(p.inr_per_unit) for p in series.points])
    changes = (values[horizon_days:] / values[:-horizon_days] - 1.0) * 100.0
    two = Decimal("0.01")
    return ReplayResult(
        currency=series.currency,
        horizon_days=horizon_days,
        window_days=window_days,
        samples=len(changes),
        worst_pct=Decimal(str(changes.max())).quantize(two, rounding=ROUND_HALF_UP),
        best_pct=Decimal(str(changes.min())).quantize(two, rounding=ROUND_HALF_UP),
        median_pct=Decimal(str(np.median(changes))).quantize(two, rounding=ROUND_HALF_UP),
    )


def _validate(currency: str) -> str:
    c = currency.upper()
    if c not in CURRENCIES:
        raise ValueError(f"Unsupported currency: {currency}")
    return c
