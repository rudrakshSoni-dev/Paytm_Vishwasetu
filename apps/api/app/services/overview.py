"""Deterministic financial overview: the numbers every dashboard and agent builds on."""

from dataclasses import asdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.engine import cashflow_summary, expand_occurrences, money, obligation_calendar
from app.finance.types import Direction
from app.fx import service as fx
from app.rules.service import remittance_params
from app.services.user_data import UserFinancials

ZERO = Decimal(0)


async def build_overview(
    db: AsyncSession, data: UserFinancials, as_of: date | None = None
) -> dict[str, Any]:
    today = as_of or date.today()
    latest = await fx.latest_rates(db, today)
    rates = await fx.rate_provider(db, today)
    base = data.base_currency
    obligations = data.obligation_inputs()

    summary = cashflow_summary(
        data.income_inputs(),
        obligations,
        rates,
        base,
        today,
        savings=data.profile.savings_balance or ZERO,
        savings_currency=data.profile.savings_currency or base,
    )
    calendar = obligation_calendar(obligations, rates, today, base, months=12)

    upcoming = [
        item
        for month in calendar
        for item in month.items
        if item.due_date <= today + timedelta(days=89)
    ][:12]

    # FX exposure: what each currency's obligations cost in INR over the next 12 months.
    horizon = today + timedelta(days=365)
    exposure: dict[str, dict[str, Decimal]] = {}
    flows: dict[str, dict[str, Decimal]] = {}
    for ob in obligations:
        n = len(expand_occurrences(ob, today, horizon))
        if not n:
            continue
        foreign_total = ob.amount * n
        inr_total = foreign_total * rates.inr_per_unit(ob.currency)
        if ob.currency != "INR":
            e = exposure.setdefault(
                ob.currency, {"amount_foreign_12m": ZERO, "amount_inr_12m": ZERO}
            )
            e["amount_foreign_12m"] += foreign_total
            e["amount_inr_12m"] += inr_total
        # Corridor flows for the globe, keyed by the user's residence currency.
        corridor = ob.currency if ob.currency != "INR" else base
        f = flows.setdefault(corridor, {"outbound_inr_12m": ZERO, "inbound_inr_12m": ZERO})
        if ob.direction == Direction.ABROAD_TO_INDIA:
            f["inbound_inr_12m"] += inr_total
        elif ob.direction in (Direction.INDIA_TO_ABROAD, Direction.ABROAD_LOCAL):
            f["outbound_inr_12m"] += inr_total

    params = await remittance_params(db)
    lrs_used = data.profile.lrs_used_this_fy_usd or ZERO

    return {
        "as_of": today,
        "base_currency": base,
        "simulated": True,
        "rates": {c: r.inr_per_unit for c, r in latest.items()},
        "cashflow": asdict(summary),
        "calendar": [
            {
                "month": m.month,
                "total_inr": m.total_inr,
                "total_base": m.total_base,
                "by_direction_inr": m.by_direction_inr,
                "items": [asdict(i) for i in m.items],
            }
            for m in calendar
        ],
        "upcoming": [asdict(i) for i in upcoming],
        "exposure": [
            {
                "currency": c,
                "amount_foreign_12m": money(v["amount_foreign_12m"]),
                "amount_inr_12m": money(v["amount_inr_12m"]),
                "rate": latest[c].inr_per_unit if c in latest else None,
            }
            for c, v in sorted(exposure.items(), key=lambda kv: -kv[1]["amount_inr_12m"])
        ],
        "flows": [
            {"currency": c, **{k: money(v) for k, v in f.items()}}
            for c, f in flows.items()
            if c != "INR"
        ],
        "lrs": {
            "used_usd": money(lrs_used),
            "limit_usd": params.lrs_limit_usd,
            "headroom_usd": money(max(params.lrs_limit_usd - lrs_used, ZERO)),
            "rule_id": params.rule_ids["lrs"],
        },
    }
