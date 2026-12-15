"""Turn verified extracted fields into suggested obligations / incomes (ObligationIn shape).

Every suggestion is deterministic: amounts and dates are parsed from verified fields, and an EMI
is only computed (with the finance engine) when the document states principal, rate and tenure.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.finance.engine import emi

SUPPORTED = ("INR", "USD", "GBP", "CAD", "AUD", "AED", "EUR")
SYMBOLS = {
    "₹": "INR",
    "rs": "INR",
    "inr": "INR",
    "£": "GBP",
    "€": "EUR",
    "c$": "CAD",
    "ca$": "CAD",
    "a$": "AUD",
    "au$": "AUD",
    "us$": "USD",
    "$": "USD",
    "aed": "AED",
    "dhs": "AED",
    "د.إ": "AED",
}
DATE_FORMATS = (
    "%Y-%m-%d",
    "%d %B %Y",
    "%d %b %Y",
    "%B %d, %Y",
    "%b %d, %Y",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d %B, %Y",
    "%B %Y",
    "%b %Y",
)


def parse_amount(text: str | None) -> Decimal | None:
    if not text:
        return None
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text.replace(" ", " "))
    if not m:
        return None
    try:
        value = Decimal(m.group(0).replace(",", ""))
    except InvalidOperation:
        return None
    # Indian shorthand: "₹12.5 lakh" / "1.2 crore"
    low = text.lower()
    if "lakh" in low or "lac" in low:
        value *= 100_000
    elif "crore" in low:
        value *= 10_000_000
    return value.quantize(Decimal("0.01"))


def detect_currency(*texts: str | None, default: str | None = None) -> str | None:
    for text in texts:
        if not text:
            continue
        upper = text.upper()
        for code in SUPPORTED:
            if re.search(rf"\b{code}\b", upper):
                return code
        low = text.lower()
        for sym in sorted(SYMBOLS, key=len, reverse=True):
            if sym in low:
                return SYMBOLS[sym]
    return default


def parse_date(text: str | None) -> date | None:
    if not text:
        return None
    cleaned = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", text.strip())
    cleaned = re.sub(r"\s+", " ", cleaned)
    candidates = [cleaned] + re.findall(
        r"\d{4}-\d{2}-\d{2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{4}"
        r"|\d{1,2} [A-Za-z]+,? \d{4}|[A-Za-z]+ \d{1,2},? \d{4}",
        cleaned,
    )
    for cand in candidates:
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(cand.strip(" ."), fmt).date()
            except ValueError:
                continue
    return None


def parse_int(text: str | None) -> int | None:
    if not text:
        return None
    m = re.search(r"\d+", text.replace(",", ""))
    if not m:
        return None
    n = int(m.group(0))
    if re.search(r"\byears?\b|\byrs?\b", text.lower()):
        n *= 12
    return n


def next_month_day(today: date, day: int) -> date:
    y, m = (
        (today.year, today.month)
        if today.day < day
        else ((today.year + (today.month // 12)), (today.month % 12) + 1)
    )
    return date(y, m, min(day, calendar.monthrange(y, m)[1]))


def _ob(
    label: str,
    category: str,
    amount: Decimal,
    currency: str,
    frequency: str,
    due: date,
    direction: str,
    payee: str | None = None,
    end: date | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    return {
        "label": label[:160],
        "category": category,
        "amount": str(amount),
        "currency": currency,
        "frequency": frequency,
        "next_due_date": due.isoformat(),
        "end_date": end.isoformat() if end else None,
        "direction": direction,
        "payee": payee[:160] if payee else None,
        "notes": notes,
    }


def suggest(
    doc_type: str, fields: list[dict[str, Any]], today: date, base_currency: str | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (suggested_obligations, suggested_incomes)."""
    v = {f["name"]: f["value"] for f in fields}
    ccy = detect_currency(v.get("currency"), *v.values(), default=base_currency)
    obligations: list[dict[str, Any]] = []
    incomes: list[dict[str, Any]] = []
    if ccy not in SUPPORTED:
        ccy = None

    if doc_type == "tuition_invoice":
        payee = v.get("institution")
        for n in (1, 2, 3):
            amount = parse_amount(v.get(f"instalment_{n}_amount"))
            due = parse_date(v.get(f"instalment_{n}_due"))
            if amount and due and ccy:
                obligations.append(
                    _ob(
                        f"Tuition instalment {n}",
                        "tuition",
                        amount,
                        ccy,
                        "one_time",
                        due,
                        "india_to_abroad",
                        payee,
                        notes="From uploaded tuition invoice",
                    )
                )
        if not obligations:
            total = parse_amount(v.get("total_amount"))
            due = parse_date(v.get("instalment_1_due")) or parse_date(v.get("invoice_date"))
            if total and due and ccy:
                obligations.append(
                    _ob("Tuition", "tuition", total, ccy, "one_time", due, "india_to_abroad", payee)
                )

    elif doc_type in ("offer_letter", "i20_cas"):
        payee = v.get("institution")
        deposit = parse_amount(v.get("deposit_amount"))
        deposit_due = parse_date(v.get("deposit_due"))
        if deposit and deposit_due and ccy:
            obligations.append(
                _ob(
                    "Tuition deposit",
                    "tuition",
                    deposit,
                    ccy,
                    "one_time",
                    deposit_due,
                    "india_to_abroad",
                    payee,
                )
            )
        tuition = parse_amount(v.get("tuition_fee"))
        start = parse_date(v.get("start_date")) or parse_date(v.get("program_start"))
        if tuition and start and ccy:
            balance = tuition - deposit if deposit and deposit < tuition else tuition
            obligations.append(
                _ob(
                    "First-year tuition" + (" (balance)" if deposit else ""),
                    "tuition",
                    balance,
                    ccy,
                    "one_time",
                    start,
                    "india_to_abroad",
                    payee,
                )
            )

    elif doc_type == "rent_agreement":
        rent = parse_amount(v.get("monthly_rent"))
        start = parse_date(v.get("start_date"))
        end = parse_date(v.get("end_date"))
        due_day = parse_int(v.get("rent_due_day")) or (start.day if start else 1)
        if rent and ccy:
            first = start if start and start >= today else next_month_day(today, min(due_day, 28))
            obligations.append(
                _ob(
                    "Rent",
                    "rent",
                    rent,
                    ccy,
                    "monthly",
                    first,
                    "abroad_local",
                    v.get("landlord"),
                    end=end,
                )
            )
        deposit = parse_amount(v.get("deposit"))
        if deposit and ccy and start and start >= today:
            obligations.append(
                _ob(
                    "Rent deposit",
                    "rent",
                    deposit,
                    ccy,
                    "one_time",
                    start,
                    "abroad_local",
                    v.get("landlord"),
                )
            )

    elif doc_type == "loan_sanction":
        loan_ccy = ccy or "INR"
        amount = parse_amount(v.get("emi_amount"))
        note = "EMI as stated in the sanction letter"
        if not amount:
            principal = parse_amount(v.get("sanctioned_amount"))
            rate = parse_amount(v.get("interest_rate"))
            tenure = parse_int(v.get("tenure_months"))
            if principal and rate is not None and tenure:
                amount = emi(principal, rate, tenure)
                note = f"EMI computed from principal, {rate}% p.a. and {tenure} months"
        start = parse_date(v.get("emi_start_date")) or next_month_day(today, 5)
        if amount:
            obligations.append(
                _ob(
                    "Education-loan EMI",
                    "education_loan_emi",
                    amount,
                    loan_ccy,
                    "monthly",
                    start,
                    "india_local",
                    v.get("lender"),
                    notes=note,
                )
            )

    elif doc_type == "payslip":
        net = parse_amount(v.get("net_pay")) or parse_amount(v.get("gross_pay"))
        if net and ccy:
            employer = v.get("employer")
            incomes.append(
                {
                    "label": f"Salary · {employer}"[:120] if employer else "Salary",
                    "kind": "salary",
                    "amount": str(net),
                    "currency": ccy,
                    "frequency": "monthly",
                    "location": "india" if ccy == "INR" else "abroad",
                }
            )

    return obligations, incomes
