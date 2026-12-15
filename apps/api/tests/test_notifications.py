from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.finance.types import Direction, Frequency, ObligationInput
from app.notifications.cron import verify_cron_secret
from app.notifications.generate import (
    PendingDocument,
    Prefs,
    UserState,
    build_drafts,
    fiscal_year,
)

TODAY = date(2026, 12, 15)


def ob(i, label, amount, currency, freq, due, direction):
    return ObligationInput(
        id=f"ob-{i}",
        label=label,
        category="other",
        amount=Decimal(amount),
        currency=currency,
        frequency=Frequency(freq),
        next_due_date=due,
        direction=Direction(direction),
    )


OBLIGATIONS = [
    ob(1, "Tuition", "14250", "GBP", "semester", TODAY + timedelta(days=5), "india_to_abroad"),
    ob(2, "Rent", "1150", "GBP", "monthly", TODAY + timedelta(days=17), "abroad_local"),
    ob(3, "Loan EMI", "38400", "INR", "monthly", TODAY + timedelta(days=9), "india_local"),
]


def state(**kw):
    base = dict(today=TODAY, prefs=Prefs(), obligations=OBLIGATIONS, segment="student")
    base.update(kw)
    return UserState(**base)


def keys(drafts):
    return [d.dedupe_key for d in drafts]


def test_obligation_reminders_within_lead_days():
    drafts = [d for d in build_drafts(state()) if d.kind == "obligation_due"]
    assert keys(drafts) == [
        f"due:ob-1:{(TODAY + timedelta(days=5)).isoformat()}",
        f"due:ob-3:{(TODAY + timedelta(days=9)).isoformat()}",
    ]
    tuition, emi = drafts
    assert tuition.link == "/app/payments?obligation=ob-1"  # cross-border
    assert emi.link == "/app"
    assert "GBP 14,250.00" in tuition.body and "in 5 days" in tuition.body


def test_generation_is_deterministic_for_dedupe():
    assert keys(build_drafts(state())) == keys(build_drafts(state()))


def test_toggles_respected():
    s = state(
        prefs=Prefs(notify_obligations=False, notify_fx=False, notify_documents=False),
        corridor_currency="GBP",
        rate_now=Decimal("118"),
        rate_week_ago=Decimal("110"),
        lrs_used_usd=Decimal("240000"),
        lrs_limit_usd=Decimal("250000"),
        pending_documents=[PendingDocument("d1", "a.pdf", datetime(2026, 12, 1))],
    )
    assert build_drafts(s) == []


def test_fx_alert_threshold_and_weekly_key():
    quiet = state(corridor_currency="GBP", rate_now=Decimal("115.5"), rate_week_ago=Decimal("115"))
    assert not [d for d in build_drafts(quiet) if d.kind == "fx_alert"]
    loud = state(corridor_currency="GBP", rate_now=Decimal("117.5"), rate_week_ago=Decimal("115"))
    (alert,) = [d for d in build_drafts(loud) if d.kind == "fx_alert"]
    assert alert.dedupe_key == "fx:GBP:2026-W51"
    assert "+2.17%" in alert.body and "more" in alert.body


def test_lrs_alert_at_80_percent():
    below = state(lrs_used_usd=Decimal("190000"), lrs_limit_usd=Decimal("250000"))
    assert not [d for d in build_drafts(below) if d.kind == "compliance"]
    above = state(lrs_used_usd=Decimal("205000"), lrs_limit_usd=Decimal("250000"))
    (alert,) = [d for d in build_drafts(above) if d.kind == "compliance"]
    assert alert.dedupe_key == "lrs:FY2026-27:80"
    assert "IN-LRS-LIMIT" in alert.body


def test_residency_alerts_for_nri():
    early = state(segment="nri", india_days=90)
    assert not [d for d in build_drafts(early) if d.kind == "compliance"]
    near = state(segment="nri", india_days=110)
    (alert,) = [d for d in build_drafts(near) if d.kind == "compliance"]
    assert alert.dedupe_key == "residency:FY2026-27:120"
    late = state(segment="nri", india_days=175)
    (alert,) = [d for d in build_drafts(late) if d.kind == "compliance"]
    assert alert.dedupe_key == "residency:FY2026-27:182"


def test_stale_documents():
    s = state(
        pending_documents=[
            PendingDocument("old", "offer.pdf", datetime(2026, 12, 10)),
            PendingDocument("new", "invoice.pdf", datetime(2026, 12, 14)),
        ]
    )
    docs = [d for d in build_drafts(s) if d.kind == "document"]
    assert keys(docs) == ["doc:old:confirm"]


def test_fiscal_year():
    assert fiscal_year(date(2026, 3, 31)) == "FY2025-26"
    assert fiscal_year(date(2026, 4, 1)) == "FY2026-27"


def test_cron_secret():
    verify_cron_secret("s3cret", "s3cret")
    for bad in (None, "", "wrong"):
        with pytest.raises(HTTPException) as exc:
            verify_cron_secret(bad, "s3cret")
        assert exc.value.status_code == 401
    with pytest.raises(HTTPException):
        verify_cron_secret("anything", "")
