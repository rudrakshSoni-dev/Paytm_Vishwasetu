"""Deterministic finance engine. Pure functions, Decimal arithmetic, no I/O and no LLM.

Every number the product shows (and every number an agent is allowed to quote) comes from here.
"""

from __future__ import annotations

import calendar
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from app.finance.types import (
    AmortisationRow,
    CalendarItem,
    CalendarMonth,
    CashflowSummary,
    Direction,
    Frequency,
    GstSlab,
    IncomeInput,
    ObligationInput,
    Purpose,
    QuoteLine,
    RemittanceQuote,
    RemittanceRuleParams,
    Scheme,
)
from app.fx.rates import RateProvider

CENT = Decimal("0.01")
RATE = Decimal("0.0001")
ZERO = Decimal("0")

# Monthly-equivalent multipliers. one_time is handled separately (it is not a recurring flow).
_MONTHLY_FACTOR: dict[Frequency, Decimal] = {
    Frequency.WEEKLY: Decimal(52) / Decimal(12),
    Frequency.MONTHLY: Decimal(1),
    Frequency.QUARTERLY: Decimal(1) / Decimal(3),
    Frequency.SEMESTER: Decimal(1) / Decimal(6),
    Frequency.ANNUAL: Decimal(1) / Decimal(12),
    Frequency.ONE_TIME: ZERO,
}

_STEP_MONTHS: dict[Frequency, int] = {
    Frequency.MONTHLY: 1,
    Frequency.QUARTERLY: 3,
    Frequency.SEMESTER: 6,
    Frequency.ANNUAL: 12,
}


def money(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Frequencies & dates
# ---------------------------------------------------------------------------


def monthly_equivalent(amount: Decimal, frequency: Frequency | str) -> Decimal:
    """Recurring amount expressed per month (unrounded). one_time → 0."""
    return amount * _MONTHLY_FACTOR[Frequency(frequency)]


def add_months(d: date, months: int, anchor_day: int | None = None) -> date:
    """Shift by whole months, clamping to month end and keeping the original anchor day."""
    day = anchor_day or d.day
    total = d.year * 12 + (d.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def expand_occurrences(ob: ObligationInput, start: date, end: date) -> list[date]:
    """All due dates of `ob` within [start, end] (inclusive), honouring `end_date`."""
    if end < start:
        return []
    last = min(end, ob.end_date) if ob.end_date else end
    freq = Frequency(ob.frequency)
    if freq == Frequency.ONE_TIME:
        return [ob.next_due_date] if start <= ob.next_due_date <= last else []

    out: list[date] = []
    if freq == Frequency.WEEKLY:
        d = ob.next_due_date
        if d < start:
            d += timedelta(weeks=-(-(start - d).days // 7))
        while d <= last:
            out.append(d)
            d += timedelta(weeks=1)
        return out

    step = _STEP_MONTHS[freq]
    anchor = ob.next_due_date.day
    k = 0
    d = ob.next_due_date
    while d < start:
        k += 1
        d = add_months(ob.next_due_date, step * k, anchor)
    while d <= last:
        out.append(d)
        k += 1
        d = add_months(ob.next_due_date, step * k, anchor)
    return out


# ---------------------------------------------------------------------------
# Conversion
# ---------------------------------------------------------------------------


def to_inr(amount: Decimal, currency: str, rates: RateProvider) -> Decimal:
    return amount * rates.inr_per_unit(currency)


def convert(amount: Decimal, from_ccy: str, to_ccy: str, rates: RateProvider) -> Decimal:
    if from_ccy.upper() == to_ccy.upper():
        return amount
    return to_inr(amount, from_ccy, rates) / rates.inr_per_unit(to_ccy)


# ---------------------------------------------------------------------------
# Calendar & cash flow
# ---------------------------------------------------------------------------


def obligation_calendar(
    obligations: Sequence[ObligationInput],
    rates: RateProvider,
    start: date,
    base_currency: str,
    months: int = 12,
) -> list[CalendarMonth]:
    """Month-by-month obligation totals starting at the month containing `start`."""
    first = start.replace(day=1)
    result: list[CalendarMonth] = []
    for m in range(months):
        m_start = add_months(first, m, 1)
        m_end = add_months(first, m + 1, 1) - timedelta(days=1)
        lo = max(m_start, start)
        items: list[CalendarItem] = []
        by_dir: dict[str, Decimal] = {d.value: ZERO for d in Direction}
        for ob in obligations:
            for due in expand_occurrences(ob, lo, m_end):
                inr = money(to_inr(ob.amount, ob.currency, rates))
                items.append(
                    CalendarItem(
                        obligation_id=ob.id,
                        label=ob.label,
                        category=ob.category,
                        due_date=due,
                        amount=money(ob.amount),
                        currency=ob.currency,
                        amount_inr=inr,
                        direction=Direction(ob.direction),
                    )
                )
                by_dir[Direction(ob.direction).value] += inr
        items.sort(key=lambda i: (i.due_date, i.label))
        total_inr = sum((i.amount_inr for i in items), ZERO)
        result.append(
            CalendarMonth(
                month=f"{m_start.year:04d}-{m_start.month:02d}",
                total_inr=money(total_inr),
                total_base=money(total_inr / rates.inr_per_unit(base_currency)),
                by_direction_inr={k: money(v) for k, v in by_dir.items()},
                items=items,
            )
        )
    return result


def cashflow_summary(
    incomes: Iterable[IncomeInput],
    obligations: Sequence[ObligationInput],
    rates: RateProvider,
    base_currency: str,
    as_of: date,
    savings: Decimal = ZERO,
    savings_currency: str | None = None,
) -> CashflowSummary:
    """Monthly income vs. outflow in the base currency, with runway from savings.

    One-time obligations due in the next 12 months are amortised over 12 months so that a large
    tuition payment shows up as pressure on the monthly budget rather than disappearing.
    """
    income = sum(
        (
            convert(monthly_equivalent(i.amount, i.frequency), i.currency, base_currency, rates)
            for i in incomes
        ),
        ZERO,
    )
    horizon = add_months(as_of, 12) - timedelta(days=1)
    recurring = ZERO
    one_time = ZERO
    for ob in obligations:
        if Frequency(ob.frequency) == Frequency.ONE_TIME:
            if as_of <= ob.next_due_date <= horizon:
                one_time += convert(ob.amount, ob.currency, base_currency, rates)
        elif not ob.end_date or ob.end_date >= as_of:
            recurring += convert(
                monthly_equivalent(ob.amount, ob.frequency), ob.currency, base_currency, rates
            )
    outflow = recurring + one_time / 12
    surplus = income - outflow

    upcoming = ZERO
    window_end = as_of + timedelta(days=89)
    for ob in obligations:
        n = len(expand_occurrences(ob, as_of, window_end))
        if n:
            upcoming += convert(ob.amount * n, ob.currency, base_currency, rates)

    savings_base = convert(savings, savings_currency or base_currency, base_currency, rates)
    runway: Decimal | None = None
    if surplus < 0:
        runway = (savings_base / -surplus).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

    return CashflowSummary(
        base_currency=base_currency,
        monthly_income=money(income),
        monthly_outflow=money(outflow),
        monthly_surplus=money(surplus),
        savings=money(savings_base),
        runway_months=runway,
        upcoming_90d_total=money(upcoming),
        one_time_next_12m=money(one_time),
    )


# ---------------------------------------------------------------------------
# Loans & savings
# ---------------------------------------------------------------------------


def emi(principal: Decimal, annual_rate_pct: Decimal, tenure_months: int) -> Decimal:
    """Equated monthly instalment: P·r·(1+r)^n / ((1+r)^n − 1)."""
    if tenure_months <= 0:
        raise ValueError("tenure_months must be positive")
    if principal <= 0:
        return ZERO
    with localcontext() as ctx:
        ctx.prec = 34
        r = annual_rate_pct / Decimal(1200)
        if r == 0:
            return money(principal / tenure_months)
        f = (1 + r) ** tenure_months
        return money(principal * r * f / (f - 1))


def amortisation_schedule(
    principal: Decimal, annual_rate_pct: Decimal, tenure_months: int
) -> list[AmortisationRow]:
    payment = emi(principal, annual_rate_pct, tenure_months)
    r = annual_rate_pct / Decimal(1200)
    balance = principal
    rows: list[AmortisationRow] = []
    for m in range(1, tenure_months + 1):
        interest = money(balance * r)
        principal_part = payment - interest
        if m == tenure_months:  # absorb rounding drift in the final instalment
            principal_part = balance
        balance = money(balance - principal_part)
        rows.append(
            AmortisationRow(
                month=m,
                payment=money(principal_part + interest),
                interest=interest,
                principal=money(principal_part),
                balance=balance,
            )
        )
    return rows


def savings_target_monthly(
    target: Decimal, current: Decimal, months: int, annual_return_pct: Decimal = ZERO
) -> Decimal:
    """Monthly contribution needed to reach `target` in `months` (end-of-month deposits)."""
    if months <= 0:
        raise ValueError("months must be positive")
    with localcontext() as ctx:
        ctx.prec = 34
        r = annual_return_pct / Decimal(1200)
        if r == 0:
            needed = (target - current) / months
        else:
            growth = (1 + r) ** months
            needed = (target - current * growth) * r / (growth - 1)
    return money(max(needed, ZERO))


# ---------------------------------------------------------------------------
# Remittance quote (GST, TCS, LRS)
# ---------------------------------------------------------------------------


def gst_taxable_value(gross_inr: Decimal, slabs: Sequence[GstSlab]) -> Decimal:
    """Value of the currency-conversion service under the slab method (CGST Rule 32(2)(b))."""
    for slab in slabs:
        if slab.upto_inr is None or gross_inr <= slab.upto_inr:
            value = slab.base_value_inr + (gross_inr - slab.over_inr) * slab.rate_pct / 100
            if slab.min_value_inr is not None:
                value = max(value, slab.min_value_inr)
            if slab.max_value_inr is not None:
                value = min(value, slab.max_value_inr)
            return money(value)
    raise ValueError("GST slabs do not cover the amount")


def gst_on_conversion(gross_inr: Decimal, params: RemittanceRuleParams) -> Decimal:
    return money(gst_taxable_value(gross_inr, params.gst_slabs) * params.gst_rate_pct / 100)


def tcs_amount(
    amount_inr: Decimal,
    purpose: Purpose | str,
    used_this_fy_inr: Decimal,
    params: RemittanceRuleParams,
) -> Decimal:
    """TCS on this remittance given what has already been remitted under LRS this financial year.

    Only the part of this remittance that pushes the cumulative total above the threshold is taxed.
    """
    p = Purpose(purpose).value
    rate = params.tcs_rates_pct.get(p, params.tcs_rates_pct["other"])
    if rate == 0:
        return ZERO
    threshold = ZERO if p in params.tcs_no_threshold_purposes else params.tcs_threshold_inr
    before = max(used_this_fy_inr - threshold, ZERO)
    after = max(used_this_fy_inr + amount_inr - threshold, ZERO)
    return money((after - before) * rate / 100)


def remittance_quote(
    *,
    amount_foreign: Decimal,
    currency: str,
    mid_rate: Decimal,
    usd_inr_rate: Decimal,
    params: RemittanceRuleParams,
    scheme: Scheme | str = Scheme.LRS,
    purpose: Purpose | str = Purpose.OTHER,
    spread_bps: Decimal = Decimal("50"),
    flat_fee_inr: Decimal = ZERO,
    used_this_fy_inr: Decimal = ZERO,
    used_this_fy_usd: Decimal = ZERO,
) -> RemittanceQuote:
    """Itemised, deterministic cost of a (simulated) remittance.

    mid_rate is INR per foreign unit. For outbound schemes the customer buys foreign currency,
    so the spread raises the rate; for inbound the customer sells it, so the spread lowers it.
    """
    scheme = Scheme(scheme)
    purpose = Purpose(purpose)
    if amount_foreign <= 0:
        raise ValueError("amount_foreign must be positive")
    if mid_rate <= 0 or usd_inr_rate <= 0:
        raise ValueError("rates must be positive")

    outbound = scheme != Scheme.INBOUND
    sign = 1 if outbound else -1
    applied = (mid_rate * (1 + sign * spread_bps / Decimal(10000))).quantize(
        RATE, rounding=ROUND_HALF_UP
    )
    converted = money(amount_foreign * applied)
    markup = money(abs(amount_foreign * (applied - mid_rate)))
    gst = gst_on_conversion(converted, params)
    fee = money(flat_fee_inr)
    ids = params.rule_ids
    warnings: list[str] = []
    cited = [ids["gst"]]

    tcs = ZERO
    limit: Decimal | None = None
    if scheme == Scheme.LRS:
        tcs = tcs_amount(converted, purpose, used_this_fy_inr, params)
        limit = params.lrs_limit_usd
        cited += [ids["tcs"], ids["lrs"]]
    elif scheme == Scheme.NRO_REPATRIATION:
        limit = params.nro_repatriation_limit_usd
        cited.append(ids["nro"])

    amount_usd = money(converted / usd_inr_rate)
    headroom: Decimal | None = None
    within = True
    if limit is not None:
        headroom = money(limit - used_this_fy_usd - amount_usd)
        within = headroom >= 0
        if not within:
            warnings.append(
                f"Exceeds the {scheme.value.upper()} annual limit of USD {limit:,.0f}; "
                "prior RBI approval would be required."
            )
    if tcs > 0:
        warnings.append(
            "TCS is not a fee: it can be claimed as credit against your income tax liability."
        )

    if outbound:
        total = converted + fee + gst + tcs
        effective = ((converted + fee + gst) / amount_foreign).quantize(
            RATE, rounding=ROUND_HALF_UP
        )
    else:
        total = converted - fee - gst  # INR the recipient receives
        effective = (total / amount_foreign).quantize(RATE, rounding=ROUND_HALF_UP)

    lines = [
        QuoteLine("mid", "At mid-market rate", money(amount_foreign * mid_rate)),
        QuoteLine("markup", "Provider FX margin", markup),
        QuoteLine("fee", "Transfer fee", fee),
        QuoteLine("gst", "GST on currency conversion", gst, ids["gst"]),
    ]
    if scheme == Scheme.LRS:
        lines.append(QuoteLine("tcs", "TCS (adjustable against tax)", tcs, ids["tcs"]))

    return RemittanceQuote(
        currency=currency.upper(),
        amount_foreign=money(amount_foreign),
        scheme=scheme,
        purpose=purpose,
        mid_rate=mid_rate,
        applied_rate=applied,
        spread_bps=spread_bps,
        converted_inr=converted,
        markup_inr=markup,
        fee_inr=fee,
        gst_inr=gst,
        tcs_inr=tcs,
        total_inr=money(total),
        effective_rate=effective,
        tcs_creditable=tcs > 0,
        limit_usd=limit,
        used_usd_before=money(used_this_fy_usd),
        amount_usd=amount_usd,
        headroom_usd_after=headroom,
        within_limit=within,
        lines=lines,
        warnings=warnings,
        rule_ids=cited,
    )


# ---------------------------------------------------------------------------
# Rule parameter extraction
# ---------------------------------------------------------------------------

RULE_LRS = "IN-LRS-LIMIT"
RULE_TCS = "IN-TCS-LRS"
RULE_GST = "IN-GST-FX-CONVERSION"
RULE_NRO = "IN-NRO-REPATRIATION"


def _d(v: Any) -> Decimal:
    return Decimal(str(v))


def _opt(v: Any) -> Decimal | None:
    return None if v is None else _d(v)


def rule_params_from_rules(rules: Iterable[Mapping[str, Any]]) -> RemittanceRuleParams:
    """Build engine parameters from regulatory_rules rows (dicts with `id` and `parameters`)."""
    by_id = {r["id"]: r.get("parameters") or {} for r in rules}
    missing = [k for k in (RULE_LRS, RULE_TCS, RULE_GST, RULE_NRO) if k not in by_id]
    if missing:
        raise ValueError(f"Missing regulatory rules: {', '.join(missing)}")
    tcs = by_id[RULE_TCS]
    gst = by_id[RULE_GST]
    return RemittanceRuleParams(
        lrs_limit_usd=_d(by_id[RULE_LRS]["limit_usd"]),
        nro_repatriation_limit_usd=_d(by_id[RULE_NRO]["limit_usd"]),
        tcs_threshold_inr=_d(tcs["threshold_inr"]),
        tcs_rates_pct={k: _d(v) for k, v in tcs["rates_pct"].items()},
        tcs_no_threshold_purposes=frozenset(tcs.get("no_threshold_purposes", [])),
        gst_rate_pct=_d(gst["gst_rate_pct"]),
        gst_slabs=tuple(
            GstSlab(
                upto_inr=_opt(s.get("upto_inr")),
                base_value_inr=_d(s["base_value_inr"]),
                rate_pct=_d(s["rate_pct"]),
                over_inr=_d(s["over_inr"]),
                min_value_inr=_opt(s.get("min_value_inr")),
                max_value_inr=_opt(s.get("max_value_inr")),
            )
            for s in gst["slabs"]
        ),
        rule_ids={"lrs": RULE_LRS, "tcs": RULE_TCS, "gst": RULE_GST, "nro": RULE_NRO},
    )
