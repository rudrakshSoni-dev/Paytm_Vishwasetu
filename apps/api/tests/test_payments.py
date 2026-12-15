from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.finance.engine import remittance_quote
from app.finance.types import Purpose, Scheme
from app.payments.compliance import PurposeDocument, build_checklist
from app.payments.selection import default_purpose, select_scheme
from app.payments.state import (
    InvalidTransitionError,
    PaymentStatus,
    assert_transition,
    can_transition,
    progression,
)
from app.rules.seed_data import RULES

S = PaymentStatus
KNOWN = {r["id"] for r in RULES}


# ------------------------------------------------------------------ state machine


def test_happy_path_transitions():
    path = [
        S.DRAFT,
        S.QUOTED,
        S.COMPLIANCE_CHECKED,
        S.CONSENTED,
        S.SIMULATED_SUBMITTED,
        S.SIMULATED_PROCESSING,
        S.SIMULATED_SETTLED,
    ]
    for a, b in zip(path, path[1:], strict=False):
        assert assert_transition(a, b) == b


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (S.COMPLIANCE_CHECKED, S.SIMULATED_SUBMITTED),  # cannot skip consent
        (S.DRAFT, S.CONSENTED),
        (S.SIMULATED_SUBMITTED, S.CANCELLED),  # cannot cancel once handed off
        (S.SIMULATED_SETTLED, S.SIMULATED_PROCESSING),
        (S.CANCELLED, S.QUOTED),
    ],
)
def test_invalid_transitions(current, target):
    assert not can_transition(current, target)
    with pytest.raises(InvalidTransitionError):
        assert_transition(current, target)


def test_cancel_allowed_before_submission():
    for s in (S.DRAFT, S.QUOTED, S.COMPLIANCE_CHECKED, S.CONSENTED):
        assert can_transition(s, S.CANCELLED)


def test_lazy_progression_timing():
    t0 = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
    assert progression(S.SIMULATED_SUBMITTED, t0, t0 + timedelta(seconds=19)) == []
    steps = progression(S.SIMULATED_SUBMITTED, t0, t0 + timedelta(seconds=20))
    assert steps == [(S.SIMULATED_PROCESSING, t0 + timedelta(seconds=20))]
    steps = progression(S.SIMULATED_SUBMITTED, t0, t0 + timedelta(seconds=90))
    assert [s for s, _ in steps] == [S.SIMULATED_PROCESSING, S.SIMULATED_SETTLED]
    assert steps[1][1] == t0 + timedelta(seconds=60)
    # Already processing: only settlement remains, and only once 60 s have passed.
    assert progression(S.SIMULATED_PROCESSING, t0, t0 + timedelta(seconds=59)) == []
    assert [s for s, _ in progression(S.SIMULATED_PROCESSING, t0, t0 + timedelta(seconds=61))] == [
        S.SIMULATED_SETTLED
    ]
    assert progression(S.SIMULATED_SETTLED, t0, t0 + timedelta(hours=1)) == []
    assert progression(S.CONSENTED, t0, t0 + timedelta(hours=1)) == []


# ------------------------------------------------------------------ scheme & purpose


def test_scheme_selection():
    assert select_scheme("india_to_abroad", "student") == Scheme.LRS
    assert select_scheme("india_to_abroad", None) == Scheme.LRS
    assert select_scheme("india_to_abroad", "nri") == Scheme.NRO_REPATRIATION
    assert select_scheme("abroad_to_india", "nri") == Scheme.INBOUND
    assert select_scheme("abroad_to_india", "student") == Scheme.INBOUND


def test_purpose_defaults():
    assert default_purpose("tuition", "india_to_abroad", []) == Purpose.EDUCATION
    assert (
        default_purpose("tuition", "india_to_abroad", ["loan", "family"]) == Purpose.EDUCATION_LOAN
    )
    assert default_purpose("rent", "india_to_abroad", ["family"]) == Purpose.EDUCATION
    assert default_purpose("family_support", "abroad_to_india") == Purpose.FAMILY_MAINTENANCE
    assert default_purpose("family_support", "india_to_abroad") == Purpose.FAMILY_MAINTENANCE
    assert default_purpose(None, "india_to_abroad") == Purpose.OTHER
    assert default_purpose("tuition", "india_to_abroad", ["loan"], "nri") == Purpose.EDUCATION


# ------------------------------------------------------------------ compliance checklist


def _quote(params, *, scheme=Scheme.LRS, purpose=Purpose.EDUCATION, amount="14250", used_usd="0"):
    usd = Decimal("88")
    return remittance_quote(
        amount_foreign=Decimal(amount),
        currency="GBP",
        mid_rate=Decimal("115"),
        usd_inr_rate=usd,
        params=params,
        scheme=scheme,
        purpose=purpose,
        used_this_fy_usd=Decimal(used_usd),
        used_this_fy_inr=Decimal(used_usd) * usd,
    )


def _items(checklist):
    return {i["id"]: i for i in checklist["items"]}


def test_lrs_headroom_exceeded_is_blocking(params):
    q = _quote(params, used_usd="240000")
    c = build_checklist(q, known_rule_ids=KNOWN)
    item = _items(c)["lrs_limit"]
    assert item["status"] == "action_required"
    assert item["blocking"] is True
    assert item["rule_id"] == "IN-LRS-LIMIT"
    assert c["blocking"] is True


def test_lrs_within_limit_ok_and_tcs_warning(params):
    q = _quote(params, amount="14250")  # ~₹16.4L, above the TCS threshold
    c = build_checklist(q, known_rule_ids=KNOWN)
    items = _items(c)
    assert items["lrs_limit"]["status"] == "ok"
    assert q.tcs_inr > 0
    assert items["tcs"]["status"] == "warning"
    assert items["tcs"]["rule_id"] == "IN-TCS-LRS"
    assert items["form_a2"]["rule_id"] == "IN-FORM-A2"
    assert c["blocking"] is False


def test_education_loan_has_no_tcs(params):
    q = _quote(params, purpose=Purpose.EDUCATION_LOAN)
    items = _items(build_checklist(q, known_rule_ids=KNOWN))
    assert items["tcs"]["status"] == "ok"
    assert "loan" in items["tcs"]["detail"]


def test_purpose_document_missing_then_linked(params):
    q = _quote(params)
    missing = _items(build_checklist(q, known_rule_ids=KNOWN))["purpose_document"]
    assert missing["status"] == "action_required"
    assert missing["blocking"] is False
    doc = PurposeDocument("d1", "lse-invoice.pdf", "tuition_invoice")
    linked = _items(build_checklist(q, known_rule_ids=KNOWN, purpose_document=doc))
    assert linked["purpose_document"]["status"] == "ok"
    assert "lse-invoice.pdf" in linked["purpose_document"]["detail"]


def test_nro_repatriation_requires_15ca_cb(params):
    q = _quote(params, scheme=Scheme.NRO_REPATRIATION, amount="10000")
    c = build_checklist(q, known_rule_ids=KNOWN, part_a_threshold_inr=Decimal("500000"))
    items = _items(c)
    assert items["form_15ca_15cb"]["status"] == "action_required"
    assert items["form_15ca_15cb"]["rule_id"] == "IN-15CA-15CB"
    assert "Part C" in items["form_15ca_15cb"]["detail"]
    assert items["nro_repatriation_limit"]["rule_id"] == "IN-NRO-REPATRIATION"
    assert "tcs" not in items and "form_a2" not in items


def test_inbound_routing_and_no_limits(params):
    q = _quote(params, scheme=Scheme.INBOUND, purpose=Purpose.FAMILY_MAINTENANCE)
    items = _items(build_checklist(q, known_rule_ids=KNOWN))
    assert set(items) == {"account_routing", "gst"}
    assert items["account_routing"]["rule_id"] == "IN-NRE-NRO-TAX"


def test_every_cited_rule_exists(params):
    for q in (
        _quote(params),
        _quote(params, scheme=Scheme.NRO_REPATRIATION),
        _quote(params, scheme=Scheme.INBOUND, purpose=Purpose.FAMILY_MAINTENANCE),
    ):
        for item in build_checklist(q, known_rule_ids=KNOWN)["items"]:
            assert item["rule_id"] in KNOWN


def test_unknown_rule_is_never_invented(params):
    q = _quote(params)
    c = build_checklist(q, known_rule_ids={"IN-LRS-LIMIT"})
    tcs = _items(c)["tcs"]
    assert tcs["rule_id"] is None
    assert "authorised dealer bank" in tcs["detail"]
