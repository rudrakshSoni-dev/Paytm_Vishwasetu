"""Document types, their fields, and structured-output schemas for extraction."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, create_model

DocType = Literal[
    "offer_letter",
    "i20_cas",
    "tuition_invoice",
    "payslip",
    "rent_agreement",
    "loan_sanction",
    "bank_statement",
    "other",
]
DOC_TYPES: tuple[str, ...] = DocType.__args__  # type: ignore[attr-defined]

# name -> (label, label synonyms the heuristic extractor looks for in "Label: value" lines)
FIELDS: dict[str, dict[str, tuple[str, tuple[str, ...]]]] = {
    "tuition_invoice": {
        "institution": ("Institution", ("institution", "university", "issued by")),
        "student_name": ("Student", ("student name", "student")),
        "student_id": ("Student ID", ("student id", "student number")),
        "invoice_date": ("Invoice date", ("invoice date", "date of issue")),
        "total_amount": (
            "Total tuition",
            ("total tuition fee", "total tuition", "total fee", "total due"),
        ),
        "currency": ("Currency", ("currency",)),
        "instalment_1_amount": ("Instalment 1", ("instalment 1 amount", "first instalment amount")),
        "instalment_1_due": (
            "Instalment 1 due",
            ("instalment 1 due date", "instalment 1 due", "first instalment due"),
        ),
        "instalment_2_amount": (
            "Instalment 2",
            ("instalment 2 amount", "second instalment amount"),
        ),
        "instalment_2_due": (
            "Instalment 2 due",
            ("instalment 2 due date", "instalment 2 due", "second instalment due"),
        ),
    },
    "offer_letter": {
        "institution": ("Institution", ("institution", "university", "college")),
        "student_name": ("Student", ("student name", "applicant name", "student")),
        "program": ("Programme", ("programme", "program", "course")),
        "start_date": ("Start date", ("start date", "program start date", "commencement date")),
        "tuition_fee": ("Tuition fee", ("annual tuition fee", "tuition fee", "first year tuition")),
        "currency": ("Currency", ("currency",)),
        "deposit_amount": ("Deposit", ("tuition deposit", "deposit amount", "deposit")),
        "deposit_due": ("Deposit due", ("deposit due date", "deposit due", "acceptance deadline")),
    },
    "i20_cas": {
        "institution": ("Institution", ("school name", "sponsor name", "institution")),
        "student_name": ("Student", ("student name", "name")),
        "reference": ("Reference", ("sevis id", "cas number", "reference")),
        "program_start": (
            "Programme start",
            ("program start date", "course start date", "start date"),
        ),
        "program_end": ("Programme end", ("program end date", "course end date", "end date")),
        "tuition_fee": ("Tuition", ("tuition", "course fees", "tuition fee")),
        "living_expenses": ("Living expenses", ("living expenses", "maintenance")),
        "currency": ("Currency", ("currency",)),
    },
    "payslip": {
        "employer": ("Employer", ("employer", "company")),
        "employee_name": ("Employee", ("employee name", "employee")),
        "pay_period": ("Pay period", ("pay period", "salary month", "period")),
        "gross_pay": ("Gross pay", ("gross salary", "gross pay", "total earnings")),
        "net_pay": ("Net pay", ("net salary", "net pay", "take home")),
        "currency": ("Currency", ("currency",)),
        "pay_date": ("Pay date", ("pay date", "payment date")),
    },
    "rent_agreement": {
        "landlord": ("Landlord", ("landlord", "lessor")),
        "tenant": ("Tenant", ("tenant", "lessee")),
        "property_address": ("Property", ("property address", "property", "premises")),
        "monthly_rent": ("Monthly rent", ("monthly rent", "rent per month", "rent")),
        "currency": ("Currency", ("currency",)),
        "deposit": ("Deposit", ("security deposit", "deposit")),
        "start_date": ("Tenancy start", ("tenancy start date", "start date", "commencement date")),
        "end_date": ("Tenancy end", ("tenancy end date", "end date", "expiry date")),
        "rent_due_day": ("Rent due", ("rent due", "payment due")),
    },
    "loan_sanction": {
        "lender": ("Lender", ("lender", "issued by")),
        "borrower": ("Borrower", ("borrower", "applicant")),
        "sanctioned_amount": ("Sanctioned amount", ("sanctioned amount", "loan amount")),
        "interest_rate": ("Interest rate", ("rate of interest", "interest rate")),
        "tenure_months": ("Tenure", ("tenure", "loan tenure", "repayment period")),
        "emi_amount": ("EMI", ("emi amount", "emi", "monthly instalment")),
        "emi_start_date": (
            "EMI start",
            ("emi start date", "repayment start date", "first emi date"),
        ),
        "moratorium": ("Moratorium", ("moratorium",)),
    },
    "bank_statement": {
        "bank": ("Bank", ("bank", "bank name")),
        "account_holder": ("Account holder", ("account holder", "name")),
        "account_type": ("Account type", ("account type",)),
        "period": ("Statement period", ("statement period", "period")),
        "opening_balance": ("Opening balance", ("opening balance",)),
        "closing_balance": ("Closing balance", ("closing balance",)),
        "currency": ("Currency", ("currency",)),
    },
    "other": {},
}


def field_label(doc_type: str, name: str) -> str:
    spec = FIELDS.get(doc_type, {}).get(name)
    return spec[0] if spec else name.replace("_", " ").capitalize()


class FieldValue(BaseModel):
    value: str | None = Field(description="The value as written, or null if absent.")
    confidence: float = Field(description="0 to 1: how sure you are this value is correct.")
    page: int = Field(description="1-based page where the value appears.")
    snippet: str = Field(
        description="An exact, verbatim substring of the document text containing the value. "
        "Empty string if the value is null."
    )


@lru_cache
def extraction_schema(doc_type: str) -> type[BaseModel]:
    """Strict structured-output schema: one FieldValue per known field, plus a short summary."""
    fields = {name: (FieldValue, ...) for name in FIELDS.get(doc_type, {})}
    model = create_model(  # type: ignore[call-overload]
        f"{doc_type.title().replace('_', '')}Extraction",
        summary=(str, Field(description="One neutral sentence describing the document.")),
        **fields,
    )
    return model  # type: ignore[no-any-return]


class Classification(BaseModel):
    doc_type: DocType
    confidence: float
    reason: str


class VisionPage(BaseModel):
    page: int
    text: str


class VisionTranscript(BaseModel):
    pages: list[VisionPage]
