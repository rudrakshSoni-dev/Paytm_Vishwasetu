"""Deterministic classification and "Label: value" extraction, used before/without the LLM."""

from __future__ import annotations

import re
from typing import Any

from app.documents.ocr import OcrResult
from app.documents.specs import FIELDS

KEYWORDS: dict[str, tuple[str, ...]] = {
    "tuition_invoice": (
        "tuition fee invoice",
        "tuition invoice",
        "fee invoice",
        "instalment",
        "tuition",
        "invoice",
    ),
    "offer_letter": (
        "offer of admission",
        "letter of offer",
        "offer letter",
        "unconditional offer",
        "conditional offer",
        "pleased to offer",
    ),
    "i20_cas": (
        "form i-20",
        "i-20",
        "sevis",
        "confirmation of acceptance for studies",
        "cas number",
    ),
    "payslip": (
        "payslip",
        "pay slip",
        "salary slip",
        "net pay",
        "net salary",
        "gross salary",
        "earnings",
    ),
    "rent_agreement": (
        "tenancy agreement",
        "rental agreement",
        "lease agreement",
        "landlord",
        "tenant",
        "monthly rent",
    ),
    "loan_sanction": (
        "sanction letter",
        "loan sanction",
        "sanctioned amount",
        "rate of interest",
        "emi",
        "moratorium",
    ),
    "bank_statement": (
        "statement of account",
        "account statement",
        "opening balance",
        "closing balance",
    ),
}


def classify_heuristic(text: str) -> tuple[str, float]:
    """Return (doc_type, confidence). Confidence ≥0.75 means the heuristic is decisive."""
    t = text.lower()
    scores = {k: sum(1 for kw in kws if kw in t) for k, kws in KEYWORDS.items()}
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (best, s1), (_, s2) = ranked[0], ranked[1]
    if s1 == 0:
        return "other", 0.2
    margin = s1 - s2
    confidence = min(0.95, 0.45 + 0.12 * s1 + 0.1 * margin)
    return best, round(confidence, 2)


def extract_heuristic(doc_type: str, ocr: OcrResult) -> list[dict[str, Any]]:
    """Find "Label: value" lines for each known field. Snippets are verbatim lines."""
    specs = FIELDS.get(doc_type, {})
    found: dict[str, dict[str, Any]] = {}
    for page in ocr.pages:
        for raw in page.text.splitlines():
            line = raw.strip()
            m = re.match(
                r"^(?P<label>[A-Za-z][A-Za-z0-9 /()&'.-]{1,60}?)\s*[:–—-]\s+(?P<value>.+)$", line
            )
            if not m:
                continue
            label = m.group("label").strip().lower()
            value = m.group("value").strip()
            for name, (_, synonyms) in specs.items():
                if name in found:
                    continue
                if label in synonyms:
                    found[name] = {
                        "name": name,
                        "value": value,
                        "confidence": 0.72,
                        "page": page.number,
                        "snippet": line,
                    }
                    break
    return list(found.values())
