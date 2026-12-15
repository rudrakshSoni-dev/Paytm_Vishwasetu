from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from app.core.corridors import CURRENCIES
from app.fx.synthetic import (
    AED_PER_USD,
    generate_series,
    historical_replay,
    monte_carlo_bands,
    rate_on,
    shock_scenario,
)

END = date(2026, 12, 15)


def test_series_deterministic_and_complete():
    a = generate_series("USD", END, 730)
    b = generate_series("usd", END, 730)
    assert a == b
    assert len(a.points) == 730
    assert a.points[-1].date == END
    assert a.points[0].date == END - timedelta(days=729)
    assert a.simulated


def test_rate_for_a_date_is_stable_across_windows():
    long = generate_series("GBP", END, 730)
    short = generate_series("GBP", END - timedelta(days=10), 30)
    assert short.points[-1].inr_per_unit == long.points[-11].inr_per_unit
    assert rate_on("GBP", END) == long.points[-1].inr_per_unit


@pytest.mark.parametrize(
    ("ccy", "lo", "hi"),
    [
        ("USD", 80, 95),
        ("GBP", 100, 130),
        ("EUR", 90, 110),
        ("CAD", 58, 70),
        ("AUD", 52, 64),
        ("AED", 21, 26),
    ],
)
def test_levels_are_realistic(ccy, lo, hi):
    pts = generate_series(ccy, END, 365).points
    assert all(D(lo) < p.inr_per_unit < D(hi) for p in pts)


def test_aed_is_pegged_to_usd():
    for d in (END, END - timedelta(days=200)):
        implied = rate_on("USD", d) / AED_PER_USD
        assert abs(rate_on("AED", d) - implied) < D("0.0001")


def test_unsupported_currency():
    with pytest.raises(ValueError):
        generate_series("JPY", END, 10)
    assert set(CURRENCIES) == {"USD", "GBP", "CAD", "AUD", "AED", "EUR"}


def test_shock_scenario():
    s = shock_scenario("USD", D("10000"), D("88"), D("2"))
    assert s.shocked_rate == D("89.7600")
    assert s.base_inr == D("880000.00")
    assert s.shocked_inr == D("897600.00")
    assert s.delta_inr == D("17600.00")
    assert s.simulated


def test_monte_carlo_bands_ordering_and_widening():
    bands = monte_carlo_bands("GBP", D("117.4"), 90, n_paths=2000)
    assert bands.simulated
    assert len(bands.points) == 91
    first = bands.points[0]
    assert first.p5 == first.p95 == D("117.4000")
    for p in bands.points:
        assert p.p5 <= p.p25 <= p.p50 <= p.p75 <= p.p95
    width = [p.p95 - p.p5 for p in bands.points]
    assert width[90] > width[30] > width[1]
    assert monte_carlo_bands("GBP", D("117.4"), 90, n_paths=2000) == bands


def test_monte_carlo_validation():
    with pytest.raises(ValueError):
        monte_carlo_bands("USD", D("88"), 0)


def test_historical_replay():
    r = historical_replay("EUR", END, 365, 30)
    assert r.samples == 365
    assert r.best_pct <= r.median_pct <= r.worst_pct
    assert r.simulated
