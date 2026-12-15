"""Deterministic compliance checklist for a simulated remittance.

Every item cites a rule from the regulatory register; a rule that is not on record is never
invented — the item falls back to "check with your authorised dealer bank".
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any, Literal

from app.finance.types import Purpose, RemittanceQuote, Scheme

Status = Literal["ok", "warning", "action_required"]

RULE_LRS = "IN-LRS-LIMIT"
RULE_TCS = "IN-TCS-LRS"
RULE_GST = "IN-GST-FX-CONVERSION"
RULE_A2 = "IN-FORM-A2"
RULE_15CA = "IN-15CA-15CB"
RULE_NRO = "IN-NRO-REPATRIATION"
RULE_NRE_NRO_TAX = "IN-NRE-NRO-TAX"

# Document types (from the document agent) that evidence each purpose.
PURPOSE_DOCUMENTS: dict[Purpose, tuple[str, frozenset[str]]] = {
    Purpose.EDUCATION: (
        "University fee invoice or offer letter",
        frozenset({"tuition_invoice", "offer_letter", "i20", "cas", "admission_letter"}),
    ),
    Purpose.EDUCATION_LOAN: (
        "Loan sanction letter and university fee invoice",
        frozenset({"loan_sanction", "tuition_invoice", "offer_letter", "i20", "cas"}),
    ),
    Purpose.MEDICAL: ("Hospital estimate or invoice", frozenset({"medical_invoice"})),
}

NEAR_LIMIT_SHARE = Decimal("0.10")


@dataclass(frozen=True)
class ChecklistItem:
    id: str
    label: str
    status: Status
    detail: str
    rule_id: str | None
    blocking: bool = False


@dataclass(frozen=True)
class PurposeDocument:
    id: str
    filename: str
    doc_type: str


def _inr(x: Decimal) -> str:
    return f"₹{x:,.2f}"


def _usd(x: Decimal) -> str:
    return f"USD {x:,.0f}"


def build_checklist(
    quote: RemittanceQuote,
    *,
    known_rule_ids: Collection[str],
    purpose_document: PurposeDocument | None = None,
    part_a_threshold_inr: Decimal | None = None,
) -> dict[str, Any]:
    """Return {"items": [...], "blocking": bool} for the given quote."""
    scheme = Scheme(quote.scheme)
    purpose = Purpose(quote.purpose)
    items: list[ChecklistItem] = []

    def cite(rule_id: str) -> str | None:
        return rule_id if rule_id in known_rule_ids else None

    # Annual limit (LRS for residents, USD 1M facility for NRO repatriation).
    if scheme in (Scheme.LRS, Scheme.NRO_REPATRIATION) and quote.limit_usd is not None:
        rule = RULE_LRS if scheme == Scheme.LRS else RULE_NRO
        name = "LRS" if scheme == Scheme.LRS else "NRO repatriation"
        headroom = quote.headroom_usd_after or Decimal(0)
        if not quote.within_limit:
            items.append(
                ChecklistItem(
                    f"{scheme.value}_limit",
                    f"{name} annual limit",
                    "action_required",
                    f"This remittance ({_usd(quote.amount_usd)}) takes you past the "
                    f"{_usd(quote.limit_usd)} annual limit by {_usd(-headroom)}. "
                    "It cannot proceed without prior RBI approval.",
                    cite(rule),
                    blocking=True,
                )
            )
        else:
            near = headroom < quote.limit_usd * NEAR_LIMIT_SHARE
            items.append(
                ChecklistItem(
                    f"{scheme.value}_limit",
                    f"{name} annual limit",
                    "warning" if near else "ok",
                    f"{_usd(quote.used_usd_before)} used before this payment; "
                    f"{_usd(headroom)} of {_usd(quote.limit_usd)} remains after it.",
                    cite(rule),
                )
            )

    # TCS on LRS remittances.
    if scheme == Scheme.LRS:
        if quote.tcs_inr > 0:
            items.append(
                ChecklistItem(
                    "tcs",
                    "Tax collected at source",
                    "warning",
                    f"{_inr(quote.tcs_inr)} TCS will be collected by the bank. It is not a fee: "
                    "claim it as credit in your income-tax return.",
                    cite(RULE_TCS),
                )
            )
        else:
            reason = (
                "Education financed by a loan from a specified institution attracts no TCS."
                if purpose == Purpose.EDUCATION_LOAN
                else "This payment stays within the financial-year TCS threshold for its purpose."
            )
            items.append(
                ChecklistItem("tcs", "Tax collected at source", "ok", reason, cite(RULE_TCS))
            )

        items.append(
            ChecklistItem(
                "form_a2",
                "Form A2 and PAN",
                "ok",
                "Your bank needs Form A2 with your PAN. VishwaSetu pre-fills the purpose "
                f"({purpose.value.replace('_', ' ')}) for you to review.",
                cite(RULE_A2),
            )
        )

    # Forms 15CA/15CB when an NRI moves NRO funds abroad.
    if scheme == Scheme.NRO_REPATRIATION:
        over = part_a_threshold_inr is not None and quote.converted_inr > part_a_threshold_inr
        items.append(
            ChecklistItem(
                "form_15ca_15cb",
                "Forms 15CA / 15CB",
                "action_required",
                (
                    "Above the Part A threshold: file Form 15CA (Part C) online with a "
                    "chartered accountant's Form 15CB certificate before the bank remits."
                    if over
                    else "File Form 15CA online before the bank remits; confirm with your bank "
                    "whether a 15CB certificate is needed."
                ),
                cite(RULE_15CA),
            )
        )

    # Inbound money: which Indian account it should land in.
    if scheme == Scheme.INBOUND:
        items.append(
            ChecklistItem(
                "account_routing",
                "NRE or NRO account",
                "ok",
                "Foreign earnings should land in your NRE account (repatriable, interest tax-free "
                "in India); income earned in India belongs in NRO.",
                cite(RULE_NRE_NRO_TAX),
            )
        )

    # GST on the currency conversion — applies to every conversion.
    items.append(
        ChecklistItem(
            "gst",
            "GST on currency conversion",
            "ok",
            f"{_inr(quote.gst_inr)} GST on the conversion is included in the quote.",
            cite(RULE_GST),
        )
    )

    # Purpose documentation.
    if scheme != Scheme.INBOUND and purpose in PURPOSE_DOCUMENTS:
        what, _ = PURPOSE_DOCUMENTS[purpose]
        rule = RULE_A2 if scheme == Scheme.LRS else RULE_15CA
        if purpose_document:
            items.append(
                ChecklistItem(
                    "purpose_document",
                    "Purpose documentation",
                    "ok",
                    f"Linked to your confirmed document “{purpose_document.filename}”.",
                    cite(rule),
                )
            )
        else:
            items.append(
                ChecklistItem(
                    "purpose_document",
                    "Purpose documentation",
                    "action_required",
                    f"Attach a {what.lower()} in Documents and confirm its extraction.",
                    cite(rule),
                )
            )

    # Rules not on record are flagged honestly rather than guessed.
    out = []
    for item in items:
        d = asdict(item)
        if d["rule_id"] is None:
            d["detail"] += " (Rule not on record — confirm with your authorised dealer bank.)"
        out.append(d)
    return {"items": out, "blocking": any(i.blocking for i in items)}


def purpose_document_types(purpose: Purpose | str) -> frozenset[str]:
    entry = PURPOSE_DOCUMENTS.get(Purpose(purpose))
    return entry[1] if entry else frozenset()
