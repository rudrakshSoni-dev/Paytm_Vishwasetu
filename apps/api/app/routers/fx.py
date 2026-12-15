"""Public FX endpoints. Every response is simulated data and says so."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.corridors import CORRIDORS, CURRENCIES, INDIA_ORIGINS
from app.core.db import get_db
from app.core.ratelimit import limiter
from app.fx import service
from app.fx.synthetic import historical_replay, monte_carlo_bands, shock_scenario
from app.schemas.fx import (
    BandPointOut,
    CityOut,
    CorridorOut,
    CorridorsResponse,
    InrRangeOut,
    RatePointOut,
    RateSeriesResponse,
    ReplayOut,
    ScenarioRequest,
    ScenarioResponse,
    ShockOut,
)

router = APIRouter(prefix="/fx", tags=["fx"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
CENT = Decimal("0.01")


def _city(c) -> CityOut:  # type: ignore[no-untyped-def]
    return CityOut(name=c.name, lat=c.lat, lng=c.lng)


@router.get("/corridors", response_model=CorridorsResponse)
async def corridors(db: DbDep) -> CorridorsResponse:
    try:
        latest = await service.latest_rates(db)
    except service.RatesUnavailableError as exc:
        raise HTTPException(503, str(exc)) from exc
    out: list[CorridorOut] = []
    for ccy in CURRENCIES:
        corridor = CORRIDORS[ccy]
        pts = await service.series(db, ccy, 30, latest[ccy].date)
        out.append(
            CorridorOut(
                currency=ccy,
                country=corridor.country,
                country_name=corridor.country_name,
                hub=_city(corridor.hub),
                rate=latest[ccy].inr_per_unit,
                as_of=latest[ccy].date,
                change_30d_pct=service.change_pct(pts),
                sparkline=[r for _, r in pts],
            )
        )
    return CorridorsResponse(origins=[_city(c) for c in INDIA_ORIGINS], corridors=out)


@router.get("/rates/{currency}", response_model=RateSeriesResponse)
async def rates(
    currency: str, db: DbDep, days: Annotated[int, Query(ge=2, le=730)] = 90
) -> RateSeriesResponse:
    ccy = currency.upper()
    if ccy not in CURRENCIES:
        raise HTTPException(404, f"Unsupported currency {currency}")
    pts = await service.series(db, ccy, days)
    if not pts:
        raise HTTPException(503, "No simulated rates available — seed the database")
    return RateSeriesResponse(
        currency=ccy,
        points=[RatePointOut(date=d, rate=r) for d, r in pts],
        change_pct=service.change_pct(pts),
    )


@router.post("/scenarios", response_model=ScenarioResponse)
@limiter.limit("30/minute")
async def scenarios(request: Request, body: ScenarioRequest, db: DbDep) -> ScenarioResponse:
    try:
        spot = await service.latest_rate(db, body.currency)
    except service.RatesUnavailableError as exc:
        raise HTTPException(503, str(exc)) from exc

    shock = None
    if body.shock_pct is not None:
        s = shock_scenario(body.currency, body.amount_foreign, spot.inr_per_unit, body.shock_pct)
        shock = ShockOut(
            shock_pct=s.shock_pct,
            shocked_rate=s.shocked_rate,
            shocked_inr=s.shocked_inr,
            delta_inr=s.delta_inr,
        )

    bands = monte_carlo_bands(body.currency, spot.inr_per_unit, body.horizon_days)
    end = bands.points[-1]
    replay = historical_replay(
        body.currency, min(spot.date, date.today()), 365, min(body.horizon_days, 180)
    )

    def inr(rate: Decimal) -> Decimal:
        return (body.amount_foreign * rate).quantize(CENT, rounding=ROUND_HALF_UP)

    return ScenarioResponse(
        currency=body.currency,
        amount_foreign=body.amount_foreign,
        spot=spot.inr_per_unit,
        as_of=spot.date,
        base_inr=inr(spot.inr_per_unit),
        shock=shock,
        bands=[
            BandPointOut(day=p.day, p5=p.p5, p25=p.p25, p50=p.p50, p75=p.p75, p95=p.p95)
            for p in bands.points
        ],
        inr_at_horizon=InrRangeOut(p5=inr(end.p5), p50=inr(end.p50), p95=inr(end.p95)),
        replay=ReplayOut(
            horizon_days=replay.horizon_days,
            window_days=replay.window_days,
            worst_pct=replay.worst_pct,
            best_pct=replay.best_pct,
            median_pct=replay.median_pct,
        ),
    )
