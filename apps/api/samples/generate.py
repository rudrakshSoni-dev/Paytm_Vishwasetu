"""Generates synthetic demo documents. Every issuer, person and amount inside is fictional;
filenames follow the demo script, the content never claims to come from a real organisation.

Run: uv run python samples/generate.py
"""

from __future__ import annotations

import io
from pathlib import Path

import pymupdf as fitz
from PIL import Image

OUT = Path(__file__).parent
BANNER = "SAMPLE — SYNTHETIC DOCUMENT FOR DEMO"
BLUE = (0.0, 0.18, 0.43)
GREY = (0.35, 0.35, 0.4)


REGULAR = fitz.Font("helv")
BOLD = fitz.Font("hebo")


def _text(
    page: fitz.Page,
    pos: tuple[float, float],
    text: str,
    font: fitz.Font,
    size: float,
    color: tuple[float, float, float],
) -> None:
    # TextWriter embeds Unicode-capable fonts, so "—", "£" and "₹"-free text extract verbatim.
    tw = fitz.TextWriter(page.rect, color=color)
    tw.append(pos, text, font=font, fontsize=size)
    tw.write_text(page)


def _page(title: str, issuer: str, lines: list[str], footer: list[str]) -> fitz.Document:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4 points
    page.draw_rect(fitz.Rect(0, 0, 595, 70), color=BLUE, fill=BLUE)
    _text(page, (40, 32), issuer, BOLD, 15, (1, 1, 1))
    _text(page, (40, 54), BANNER, REGULAR, 9, (1, 0.8, 0.3))
    _text(page, (40, 110), title, BOLD, 18, BLUE)
    y = 150
    for line in lines:
        if line == "":
            y += 10
            continue
        _text(page, (40, y), line, REGULAR, 11, (0.1, 0.1, 0.12))
        y += 20
    y += 20
    for line in footer:
        _text(page, (40, y), line, REGULAR, 9, GREY)
        y += 14
    _text(page, (40, 815), BANNER, REGULAR, 8, GREY)
    return doc


def tuition_invoice() -> fitz.Document:
    return _page(
        "Tuition Fee Invoice",
        "Thames Metropolitan University",
        [
            "Invoice number: TMU-INV-2026-48213",
            "Invoice date: 2 December 2026",
            "Institution: Thames Metropolitan University, London",
            "Student name: Ananya Sharma",
            "Student ID: 2026-11873",
            "Programme: MSc Finance (full-time, 2026/27)",
            "",
            "Currency: GBP",
            "Total tuition fee: £28,500.00",
            "Instalment 1 amount: £14,250.00",
            "Instalment 1 due date: 21 January 2027",
            "Instalment 2 amount: £14,250.00",
            "Instalment 2 due date: 22 April 2027",
        ],
        [
            "Pay by international bank transfer. Quote your student ID as the reference.",
            "This invoice is fictional and was generated for the VishwaSetu prototype.",
        ],
    )


def offer_letter() -> fitz.Document:
    return _page(
        "Letter of Offer of Admission",
        "Lakeshore Institute of Technology",
        [
            "Date of issue: 18 November 2026",
            "Applicant name: Aarav Iyer",
            "Institution: Lakeshore Institute of Technology, Toronto",
            "Program: Master of Engineering, Software Systems",
            "Start date: 6 September 2027",
            "",
            "We are pleased to offer you admission to the program above.",
            "",
            "Currency: CAD",
            "Annual tuition fee: CAD 34,800.00",
            "Tuition deposit: CAD 2,000.00",
            "Deposit due date: 15 February 2027",
        ],
        ["Conditional offer. All names and amounts are fictional (VishwaSetu prototype)."],
    )


def rent_agreement() -> fitz.Document:
    return _page(
        "Assured Shorthold Tenancy Agreement",
        "Northbank Lettings Ltd",
        [
            "Landlord: Northbank Lettings Ltd",
            "Tenant: Ananya Sharma",
            "Property address: Flat 4, 18 Aldwych Court, London WC2B 4XX",
            "",
            "Currency: GBP",
            "Monthly rent: £1,150.00",
            "Security deposit: £1,327.00",
            "Tenancy start date: 1 January 2027",
            "Tenancy end date: 31 December 2027",
            "Rent due: 1st of each month",
        ],
        ["The deposit is protected in a government-approved scheme. Fictional agreement for demo."],
    )


def loan_sanction() -> fitz.Document:
    return _page(
        "Education Loan Sanction Letter",
        "Sample Education Finance Ltd",
        [
            "Reference: SEF/EDU/2026/77410",
            "Date: 10 November 2026",
            "Lender: Sample Education Finance Ltd",
            "Borrower: Ananya Sharma",
            "Purpose: Postgraduate studies abroad (MSc Finance, London)",
            "",
            "Sanctioned amount: INR 25,00,000",
            "Rate of interest: 10.75% p.a. (floating)",
            "Loan tenure: 120 months",
            "EMI start date: 5 February 2027",
            "Moratorium: none (full EMI from the start date)",
        ],
        [
            "Disbursement directly to the university against invoices. Lender name is fictional.",
        ],
    )


def payslip_png() -> bytes:
    doc = _page(
        "Payslip",
        "Gulf Horizon Technologies LLC",
        [
            "Employer: Gulf Horizon Technologies LLC, Dubai",
            "Employee name: Rahul Mehta",
            "Employee ID: GHT-0442",
            "Pay period: November 2026",
            "Pay date: 28 November 2026",
            "",
            "Currency: AED",
            "Basic salary: AED 19,200.00",
            "Housing allowance: AED 8,000.00",
            "Transport allowance: AED 4,800.00",
            "Gross salary: AED 32,000.00",
            "Deductions: AED 1,550.00",
            "Net salary: AED 30,450.00",
        ],
        ["Fictional payslip generated for the VishwaSetu prototype."],
    )
    png = doc[0].get_pixmap(dpi=160).tobytes("png")
    # A slight scanner tilt exercises the deskew step.
    img = Image.open(io.BytesIO(png)).convert("RGB").rotate(1.2, expand=True, fillcolor="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main() -> None:
    for name, build in {
        "tuition_invoice_london.pdf": tuition_invoice,
        "offer_letter_toronto.pdf": offer_letter,
        "rent_agreement_london.pdf": rent_agreement,
        "education_loan_sanction.pdf": loan_sanction,
    }.items():
        build().save(OUT / name)
    (OUT / "payslip_dubai.png").write_bytes(payslip_png())
    print("samples written to", OUT)


if __name__ == "__main__":
    main()
