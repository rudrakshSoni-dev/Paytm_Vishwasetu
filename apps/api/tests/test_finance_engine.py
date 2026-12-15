from datetime import date
from decimal import Decimal as D

import pytest

from app.finance.engine import (
    add_months,
    amortisation_schedule,
    cashflow_summary,
    emi,
    expand_occurrences,
    gst_on_conversion,
    gst_taxable_value,
    monthly_equivalent,
    obligation_calendar,
    remittance_quote,
    savings_target_monthly,
    tcs_amount,
)
from app.finance.types import Direction, Frequency, IncomeInput, ObligationInput, Purpose, Scheme


def ob(
    amount="1000",
    ccy="GBP",
    freq=Frequency.MONTHLY,
    due=date(2026, 1, 31),
    direction=Direction.ABROAD_LOCAL,
    end=None,
    id_="o1",
):
    return ObligationInput(
        id=id_,
        label=f"ob-{id_}",
        category="rent",
        amount=D(amount),
        currency=ccy,
        frequency=freq,
        next_due_date=due,
        direction=direction,
        end_date=end,
    )


# ------------------------------------------------------------------ frequencies & dates


@pytest.mark.parametrize(
    ("freq", "expected"),
    [
        (Frequency.MONTHLY, D("1200")),
        (Frequency.QUARTERLY, D("400")),
        (Frequency.SEMESTER, D("200")),
        (Frequency.ANNUAL, D("100")),
        (Frequency.ONE_TIME, D("0")),
    ],
)
def test_monthly_equivalent(freq, expected):
    assert monthly_equivalent(D("1200"), freq) == expected


def test_monthly_equivalent_weekly():
    assert monthly_equivalent(D("120"), Frequency.WEEKLY).quantize(D("0.01")) == D("520.00")


def test_add_months_clamps_and_keeps_anchor():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 2, 28), 1, anchor_day=31) == date(2026, 3, 31)
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)


def test_expand_monthly_month_end():
    dates = expand_occurrences(ob(), date(2026, 1, 1), date(2026, 4, 30))
    assert dates == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)]


def test_expand_rolls_forward_past_due_and_respects_end_date():
    o = ob(freq=Frequency.SEMESTER, due=date(2025, 1, 15), end=date(2026, 12, 31))
    assert expand_occurrences(o, date(2026, 1, 1), date(2027, 12, 31)) == [
        date(2026, 1, 15),
        date(2026, 7, 15),
    ]


def test_expand_weekly_aligns_to_start():
    o = ob(freq=Frequency.WEEKLY, due=date(2026, 12, 1))
    assert expand_occurrences(o, date(2026, 12, 10), date(2026, 12, 31)) == [
        date(2026, 12, 15),
        date(2026, 12, 22),
        date(2026, 12, 29),
    ]


def test_expand_one_time():
    o = ob(freq=Frequency.ONE_TIME, due=date(2027, 1, 10))
    assert expand_occurrences(o, date(2026, 12, 1), date(2027, 1, 31)) == [date(2027, 1, 10)]
    assert expand_occurrences(o, date(2027, 2, 1), date(2027, 3, 1)) == []


# ------------------------------------------------------------------ calendar & cashflow


def test_obligation_calendar_totals_and_directions(rates):
    obs = [
        ob(amount="1000", ccy="GBP", due=date(2026, 12, 5)),  # rent abroad, 100k INR/month
        ob(
            id_="t",
            amount="12000",
            ccy="GBP",
            freq=Frequency.SEMESTER,
            due=date(2027, 1, 20),
            direction=Direction.INDIA_TO_ABROAD,
        ),
        ob(
            id_="e",
            amount="25000",
            ccy="INR",
            due=date(2026, 12, 10),
            direction=Direction.INDIA_LOCAL,
        ),
    ]
    cal = obligation_calendar(obs, rates, start=date(2026, 12, 1), base_currency="GBP", months=12)
    assert len(cal) == 12
    dec, jan = cal[0], cal[1]
    assert dec.month == "2026-12"
    assert dec.total_inr == D("125000.00")
    assert dec.total_base == D("1250.00")
    assert jan.total_inr == D("1325000.00")
    assert jan.by_direction_inr["india_to_abroad"] == D("1200000.00")
    assert [i.obligation_id for i in jan.items] == ["o1", "e", "t"]  # sorted by due date
    jul = cal[7]
    assert jul.month == "2027-07"
    assert jul.by_direction_inr["india_to_abroad"] == D("1200000.00")


def test_calendar_starts_mid_month_excludes_earlier_dates(rates):
    cal = obligation_calendar(
        [ob(due=date(2026, 12, 5))], rates, start=date(2026, 12, 15), base_currency="GBP", months=2
    )
    assert cal[0].items == []
    assert len(cal[1].items) == 1


def test_cashflow_runway(rates):
    s = cashflow_summary(
        [],
        [ob(due=date(2026, 12, 20))],
        rates,
        "GBP",
        as_of=date(2026, 12, 15),
        savings=D("6000"),
        savings_currency="GBP",
    )
    assert s.monthly_outflow == D("1000.00")
    assert s.monthly_surplus == D("-1000.00")
    assert s.runway_months == D("6.0")


def test_cashflow_amortises_one_time_and_converts(rates):
    obs = [
        ob(due=date(2026, 12, 20)),
        ob(id_="t", amount="12000", freq=Frequency.ONE_TIME, due=date(2027, 3, 1)),
    ]
    incomes = [IncomeInput("part-time", D("100"), "GBP", Frequency.WEEKLY)]
    s = cashflow_summary(
        incomes,
        obs,
        rates,
        "GBP",
        as_of=date(2026, 12, 15),
        savings=D("600000"),
        savings_currency="INR",
    )
    assert s.monthly_income == D("433.33")
    assert s.monthly_outflow == D("2000.00")
    assert s.monthly_surplus == D("-1566.67")
    assert s.savings == D("6000.00")
    assert s.runway_months == D("3.8")
    assert s.one_time_next_12m == D("12000.00")
    # 90-day window 15 Dec – 14 Mar: rent ×3 (20 Dec, 20 Jan, 20 Feb) + tuition
    assert s.upcoming_90d_total == D("15000.00")


def test_cashflow_positive_surplus_has_no_runway(rates):
    incomes = [IncomeInput("salary", D("5000"), "GBP", Frequency.MONTHLY)]
    s = cashflow_summary(incomes, [ob()], rates, "GBP", as_of=date(2026, 1, 1))
    assert s.monthly_surplus == D("4000.00")
    assert s.runway_months is None


# ------------------------------------------------------------------ loans & savings


def test_emi_known_values():
    assert emi(D("1000000"), D("10"), 120) == D("13215.07")
    assert emi(D("100000"), D("12"), 12) == D("8884.88")
    assert emi(D("500000"), D("0"), 10) == D("50000.00")


def test_amortisation_closes_to_zero():
    rows = amortisation_schedule(D("100000"), D("12"), 12)
    assert rows[0].interest == D("1000.00")
    assert rows[0].principal == D("7884.88")
    assert rows[-1].balance == D("0.00")
    assert sum(r.principal for r in rows) == D("100000.00")


def test_savings_target():
    assert savings_target_monthly(D("120000"), D("0"), 12) == D("10000.00")
    assert savings_target_monthly(D("12000"), D("0"), 12, D("12")) == D("946.19")
    assert savings_target_monthly(D("1000"), D("5000"), 6) == D("0.00")


# ------------------------------------------------------------------ GST / TCS


@pytest.mark.parametrize(
    ("gross", "value", "gst"),
    [
        (D("10000"), D("250.00"), D("45.00")),  # 1% = 100 → minimum 250
        (D("100000"), D("1000.00"), D("180.00")),
        (D("195000"), D("1475.00"), D("265.50")),  # worked example
        (D("1000000"), D("5500.00"), D("990.00")),
        (D("2000000"), D("6500.00"), D("1170.00")),
        (D("60000000"), D("60000.00"), D("10800.00")),  # cap
    ],
)
def test_gst_slabs(params, gross, value, gst):
    assert gst_taxable_value(gross, params.gst_slabs) == value
    assert gst_on_conversion(gross, params) == gst


@pytest.mark.parametrize(
    ("amount", "purpose", "used", "expected"),
    [
        (D("1500000"), Purpose.EDUCATION_LOAN, D("0"), D("0")),
        (D("1500000"), Purpose.EDUCATION, D("0"), D("10000.00")),
        (D("500000"), Purpose.EDUCATION, D("800000"), D("6000.00")),
        (D("100000"), Purpose.EDUCATION, D("1200000"), D("2000.00")),
        (D("900000"), Purpose.FAMILY_MAINTENANCE, D("0"), D("0.00")),
        (D("1500000"), Purpose.FAMILY_MAINTENANCE, D("0"), D("100000.00")),
        (D("100000"), Purpose.OVERSEAS_TOUR, D("0"), D("2000.00")),  # no threshold
    ],
)
def test_tcs(params, amount, purpose, used, expected):
    assert tcs_amount(amount, purpose, used, params) == expected


# ------------------------------------------------------------------ quote


def test_lrs_quote_breakdown(params):
    q = remittance_quote(
        amount_foreign=D("10000"),
        currency="usd",
        mid_rate=D("88"),
        usd_inr_rate=D("88"),
        params=params,
        purpose=Purpose.EDUCATION,
        spread_bps=D("50"),
    )
    assert q.applied_rate == D("88.4400")
    assert q.converted_inr == D("884400.00")
    assert q.markup_inr == D("4400.00")
    assert q.gst_inr == D("885.96")
    assert q.tcs_inr == D("0")
    assert q.total_inr == D("885285.96")
    assert q.effective_rate == D("88.5286")
    assert q.amount_usd == D("10050.00")
    assert q.headroom_usd_after == D("239950.00")
    assert q.within_limit
    assert q.simulated
    assert set(q.rule_ids) == {"IN-GST-FX-CONVERSION", "IN-TCS-LRS", "IN-LRS-LIMIT"}
    assert [line.key for line in q.lines] == ["mid", "markup", "fee", "gst", "tcs"]


def test_lrs_quote_with_tcs_and_limit_breach(params):
    q = remittance_quote(
        amount_foreign=D("20000"),
        currency="GBP",
        mid_rate=D("100"),
        usd_inr_rate=D("88"),
        params=params,
        purpose=Purpose.OTHER,
        spread_bps=D("0"),
        flat_fee_inr=D("500"),
        used_this_fy_inr=D("900000"),
        used_this_fy_usd=D("240000"),
    )
    # converted 2,000,000; taxable above threshold = 2,900,000 − 1,000,000 = 1,900,000 → 20%
    assert q.tcs_inr == D("380000.00")
    assert q.gst_inr == D("1170.00")
    assert q.total_inr == D("2381670.00")
    assert not q.within_limit
    assert q.headroom_usd_after == D("-12727.27")
    assert any("RBI approval" in w for w in q.warnings)
    assert q.tcs_creditable


def test_inbound_quote_spread_lowers_rate(params):
    q = remittance_quote(
        amount_foreign=D("1000"),
        currency="USD",
        mid_rate=D("88"),
        usd_inr_rate=D("88"),
        params=params,
        scheme=Scheme.INBOUND,
        spread_bps=D("50"),
    )
    assert q.applied_rate == D("87.5600")
    assert q.gst_inr == D("157.61")
    assert q.tcs_inr == D("0")
    assert q.total_inr == D("87402.39")
    assert q.limit_usd is None
    assert "tcs" not in [line.key for line in q.lines]


def test_nro_quote_uses_nro_limit(params):
    q = remittance_quote(
        amount_foreign=D("50000"),
        currency="USD",
        mid_rate=D("88"),
        usd_inr_rate=D("88"),
        params=params,
        scheme=Scheme.NRO_REPATRIATION,
        spread_bps=D("0"),
        used_this_fy_usd=D("980000"),
    )
    assert q.limit_usd == D("1000000")
    assert q.tcs_inr == D("0")
    assert not q.within_limit
    assert "IN-NRO-REPATRIATION" in q.rule_ids


def test_quote_rejects_bad_input(params):
    with pytest.raises(ValueError):
        remittance_quote(
            amount_foreign=D("0"),
            currency="USD",
            mid_rate=D("88"),
            usd_inr_rate=D("88"),
            params=params,
        )
