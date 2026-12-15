from decimal import Decimal as D

from app.finance.engine import rule_params_from_rules
from app.rules.seed_data import RULES

REQUIRED = {
    "id",
    "jurisdiction",
    "category",
    "title",
    "summary",
    "parameters",
    "source_name",
    "source_url",
    "effective_from",
    "verify_with_ad_bank",
    "last_reviewed",
}


def test_rules_are_well_formed():
    ids = [r["id"] for r in RULES]
    assert len(ids) == len(set(ids))
    for r in RULES:
        assert set(r) == REQUIRED, r["id"]
        assert r["source_url"].startswith("https://")
        assert len(r["id"]) <= 48


def test_rule_coverage():
    ids = {r["id"] for r in RULES}
    assert {
        "IN-LRS-LIMIT",
        "IN-TCS-LRS",
        "IN-GST-FX-CONVERSION",
        "IN-FORM-A2",
        "IN-15CA-15CB",
        "IN-NRO-REPATRIATION",
        "IN-NRE-NRO-TAX",
        "IN-TAX-RESIDENCY",
    } <= ids
    assert {r["jurisdiction"] for r in RULES} >= {"IN", "US", "GB", "CA", "AU", "DE", "AE"}


def test_engine_params_come_from_rules():
    p = rule_params_from_rules(RULES)
    assert p.lrs_limit_usd == D("250000")
    assert p.nro_repatriation_limit_usd == D("1000000")
    assert p.tcs_threshold_inr == D("1000000")
    assert p.tcs_rates_pct["education_loan"] == D("0")
    assert p.tcs_rates_pct["other"] == D("20")
    assert p.gst_rate_pct == D("18")
    assert len(p.gst_slabs) == 3


def test_engine_params_follow_rule_changes():
    changed = [dict(r) for r in RULES]
    for r in changed:
        if r["id"] == "IN-TCS-LRS":
            r["parameters"] = {**r["parameters"], "threshold_inr": "700000"}
    assert rule_params_from_rules(changed).tcs_threshold_inr == D("700000")
