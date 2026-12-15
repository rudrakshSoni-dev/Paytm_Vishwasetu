"""Which scheme and purpose a remittance falls under. Pure functions."""

from __future__ import annotations

from app.finance.types import Purpose, Scheme

CATEGORY_PURPOSE: dict[str, Purpose] = {
    "tuition": Purpose.EDUCATION,
    "education_loan_emi": Purpose.EDUCATION,
    "visa_fees": Purpose.EDUCATION,
    "rent": Purpose.EDUCATION,
    "living": Purpose.EDUCATION,
    "insurance": Purpose.MEDICAL,
    "family_support": Purpose.FAMILY_MAINTENANCE,
    "sip": Purpose.INVESTMENT,
    "home_loan_emi": Purpose.OTHER,
    "property_tax": Purpose.OTHER,
}


def select_scheme(direction: str, segment: str | None) -> Scheme:
    """Residents remit abroad under LRS; NRIs move money abroad out of NRO; inflows are inbound."""
    if direction == "abroad_to_india":
        return Scheme.INBOUND
    if segment == "nri":
        return Scheme.NRO_REPATRIATION
    return Scheme.LRS


def default_purpose(
    category: str | None,
    direction: str,
    funding_sources: list[str] | None = None,
    segment: str | None = None,
) -> Purpose:
    if direction == "abroad_to_india":
        return Purpose.FAMILY_MAINTENANCE
    purpose = CATEGORY_PURPOSE.get(category or "", Purpose.OTHER)
    if segment == "nri" and purpose == Purpose.EDUCATION:
        # An NRI paying, e.g., a child's fees — still education, but never loan-funded by default.
        return purpose
    if purpose == Purpose.EDUCATION and "loan" in (funding_sources or []):
        return Purpose.EDUCATION_LOAN
    return purpose
