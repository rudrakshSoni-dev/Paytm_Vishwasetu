"""Document intelligence: offline tests with fixtures and a fake LLM (no DB, no network)."""

import os
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test")
os.environ.setdefault("DATABASE_URL", "postgresql://u:p@localhost:5432/db")

from app.documents import ocr as ocr_mod  # noqa: E402
from app.documents import pipeline  # noqa: E402
from app.documents.heuristics import classify_heuristic, extract_heuristic  # noqa: E402
from app.documents.mapping import parse_amount, parse_date, suggest  # noqa: E402
from app.documents.ocr import OcrPage, OcrResult, OcrUnavailableError, pdf_text_layer  # noqa: E402
from app.documents.provenance import verify_fields  # noqa: E402
from app.documents.specs import Classification, VisionPage, VisionTranscript, extraction_schema  # noqa: E402
from app.documents.validation import UploadError, sniff_signature, validate_upload  # noqa: E402
from app.finance.engine import emi  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
SAMPLES = Path(__file__).parent.parent / "samples"
TODAY = date(2026, 12, 15)


def fixture(name: str) -> bytes:
    return (FIX / name).read_bytes()


# --------------------------------------------------------------------------- validation


def test_validation_accepts_pdf_and_png():
    assert validate_upload(fixture("tuition_invoice_london.pdf"), 10) == "application/pdf"
    assert validate_upload((SAMPLES / "payslip_dubai.png").read_bytes(), 10) == "image/png"


@pytest.mark.parametrize(
    ("data", "status"),
    [(b"", 400), (b"#!/bin/sh\necho hi\n" * 10, 415), (b"MZ\x90\x00" + b"\x00" * 64, 415)],
)
def test_validation_rejects(data, status):
    with pytest.raises(UploadError) as exc:
        validate_upload(data, 10)
    assert exc.value.status_code == status


def test_validation_size_limit():
    with pytest.raises(UploadError) as exc:
        validate_upload(b"%PDF-1.7\n" + b"0" * (1024 * 1024 + 10), 1)
    assert exc.value.status_code == 413


def test_signature_fallback():
    assert sniff_signature(b"\xff\xd8\xff\xe0rest") == "image/jpeg"
    assert sniff_signature(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert sniff_signature(b"hello") is None


# --------------------------------------------------------------------------- OCR


@pytest.mark.parametrize("name", sorted(p.name for p in FIX.glob("*.pdf")))
def test_pdf_text_layer_has_text_and_normalised_boxes(name):
    result = pdf_text_layer(fixture(name))
    assert result.method == "pdf_text"
    assert result.has_text
    assert "SAMPLE — SYNTHETIC DOCUMENT FOR DEMO" in result.plain_text
    words = result.pages[0].words
    assert words
    assert all(0 <= w.x0 < w.x1 <= 1 and 0 <= w.y0 < w.y1 <= 1 for w in words)


def test_image_without_engines_raises(monkeypatch):
    monkeypatch.setattr(ocr_mod, "tesseract_available", lambda: False)
    png = (SAMPLES / "payslip_dubai.png").read_bytes()
    with pytest.raises(OcrUnavailableError):
        pipeline.ensure_text(png, "image/png", llm=None)


def test_image_falls_back_to_vision(monkeypatch):
    monkeypatch.setattr(ocr_mod, "tesseract_available", lambda: False)
    png = (SAMPLES / "payslip_dubai.png").read_bytes()
    result = pipeline.ensure_text(png, "image/png", llm=FakeLLM())
    assert result.method == "vision"
    assert "Net salary: AED 30,450.00" in result.plain_text


@pytest.mark.skipif(not ocr_mod.tesseract_available(), reason="Tesseract not installed")
def test_tesseract_reads_payslip_png():
    result = ocr_mod.run_ocr((SAMPLES / "payslip_dubai.png").read_bytes(), "image/png")
    assert result.method == "tesseract"
    assert (result.confidence or 0) > 60
    assert "30,450" in result.plain_text
    doc_type, _ = classify_heuristic(result.plain_text)
    assert doc_type == "payslip"


# --------------------------------------------------------------------------- classification


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("tuition_invoice_london.pdf", "tuition_invoice"),
        ("offer_letter_toronto.pdf", "offer_letter"),
        ("rent_agreement_london.pdf", "rent_agreement"),
        ("education_loan_sanction.pdf", "loan_sanction"),
    ],
)
def test_classification_heuristic(name, expected):
    doc_type, confidence = classify_heuristic(pdf_text_layer(fixture(name)).plain_text)
    assert doc_type == expected
    assert confidence >= pipeline.HEURISTIC_DECISIVE


def test_classification_unknown_is_other():
    assert classify_heuristic("Grocery list: milk, eggs")[0] == "other"


# --------------------------------------------------------------------------- provenance


def _ocr(text: str) -> OcrResult:
    return OcrResult(method="pdf_text", pages=[OcrPage(1, text)], confidence=100, page_count=1)


def test_provenance_keeps_real_and_drops_invented():
    ocr = _ocr("Monthly rent: £1,150.00\nTenant: Ananya Sharma")
    fields = [
        {
            "name": "monthly_rent",
            "value": "£1,150.00",
            "confidence": 0.9,
            "page": 1,
            "snippet": "Monthly rent: £1,150.00",
        },
        {
            "name": "deposit",
            "value": "£2,000",
            "confidence": 0.9,
            "page": 1,
            "snippet": "Deposit: £2,000",
        },  # not in the document
        {
            "name": "tenant",
            "value": "Ananya Sharma",
            "confidence": 1.4,
            "page": 3,
            "snippet": "Tenant:   Ananya   Sharma",
        },  # whitespace differs, wrong page hint
    ]
    kept, rejected = verify_fields(fields, ocr)
    assert [f["name"] for f in kept] == ["monthly_rent", "tenant"]
    assert [f["name"] for f in rejected] == ["deposit"]
    assert kept[1]["page"] == 1 and kept[1]["confidence"] == 1.0


def test_provenance_rejects_value_not_in_snippet():
    ocr = _ocr("Monthly rent: £1,150.00")
    kept, rejected = verify_fields(
        [
            {
                "name": "monthly_rent",
                "value": "£1,500.00",
                "confidence": 0.9,
                "page": 1,
                "snippet": "Monthly rent: £1,150.00",
            }
        ],
        ocr,
    )
    assert not kept and len(rejected) == 1


def test_provenance_bbox_from_word_boxes():
    result = pdf_text_layer(fixture("rent_agreement_london.pdf"))
    kept, _ = verify_fields(extract_heuristic("rent_agreement", result), result)
    rent = next(f for f in kept if f["name"] == "monthly_rent")
    x0, y0, x1, y1 = rent["bbox"]
    assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1


# --------------------------------------------------------------------------- mapping


def _verified(name: str, doc_type: str):
    result = pdf_text_layer(fixture(name))
    kept, rejected = verify_fields(extract_heuristic(doc_type, result), result)
    assert not rejected
    return kept


def test_tuition_invoice_maps_to_instalments():
    obligations, incomes = suggest(
        "tuition_invoice", _verified("tuition_invoice_london.pdf", "tuition_invoice"), TODAY
    )
    assert incomes == []
    assert [(o["amount"], o["currency"], o["next_due_date"]) for o in obligations] == [
        ("14250.00", "GBP", "2027-01-21"),
        ("14250.00", "GBP", "2027-04-22"),
    ]
    assert all(
        o["category"] == "tuition" and o["direction"] == "india_to_abroad" for o in obligations
    )


def test_loan_sanction_computes_emi_with_engine():
    obligations, _ = suggest(
        "loan_sanction", _verified("education_loan_sanction.pdf", "loan_sanction"), TODAY
    )
    (ob,) = obligations
    assert Decimal(ob["amount"]) == emi(Decimal("2500000"), Decimal("10.75"), 120)
    assert ob["currency"] == "INR" and ob["frequency"] == "monthly"
    assert ob["next_due_date"] == "2027-02-05"
    assert "computed" in ob["notes"]


def test_rent_agreement_maps_rent_and_deposit():
    obligations, _ = suggest(
        "rent_agreement", _verified("rent_agreement_london.pdf", "rent_agreement"), TODAY
    )
    rent = obligations[0]
    assert (rent["amount"], rent["currency"], rent["frequency"]) == ("1150.00", "GBP", "monthly")
    assert rent["end_date"] == "2027-12-31"
    assert obligations[1]["label"] == "Rent deposit"


def test_offer_letter_maps_deposit_and_balance():
    obligations, _ = suggest(
        "offer_letter", _verified("offer_letter_toronto.pdf", "offer_letter"), TODAY
    )
    assert [(o["label"], o["amount"]) for o in obligations] == [
        ("Tuition deposit", "2000.00"),
        ("First-year tuition (balance)", "32800.00"),
    ]


def test_payslip_maps_to_income():
    fields = [
        {"name": "employer", "value": "Gulf Horizon Technologies LLC"},
        {"name": "net_pay", "value": "AED 30,450.00"},
        {"name": "currency", "value": "AED"},
    ]
    obligations, incomes = suggest("payslip", fields, TODAY)
    assert obligations == []
    assert incomes[0]["amount"] == "30450.00" and incomes[0]["location"] == "abroad"


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("₹25,00,000", Decimal("2500000.00")),
        ("INR 12.5 lakh", Decimal("1250000.00")),
        ("n/a", None),
    ],
)
def test_parse_amount(text, value):
    assert parse_amount(text) == value


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("21 January 2027", date(2027, 1, 21)),
        ("2027-04-22", date(2027, 4, 22)),
        ("Due on 5th February 2027", date(2027, 2, 5)),
        ("15/02/2027", date(2027, 2, 15)),
    ],
)
def test_parse_date(text, value):
    assert parse_date(text) == value


# --------------------------------------------------------------------------- full analysis


class FakeLLM:
    """Deterministic stand-in for Gemini: one honest field and one hallucinated field."""

    model = "fake-llm"

    def classify(self, text: str) -> Classification:
        return Classification(doc_type="payslip", confidence=0.9, reason="fake")

    def extract(self, doc_type: str, text: str):
        schema = extraction_schema(doc_type)
        empty = {"value": None, "confidence": 0, "page": 1, "snippet": ""}
        data = {name: dict(empty) for name in schema.model_fields if name != "summary"}
        if doc_type == "tuition_invoice":
            data["total_amount"] = {
                "value": "£28,500.00",
                "confidence": 0.97,
                "page": 1,
                "snippet": "Total tuition fee: £28,500.00",
            }
            data["instalment_1_amount"] = {
                "value": "£14,250.00",
                "confidence": 0.95,
                "page": 1,
                "snippet": "Instalment 1 amount: £14,250.00",
            }
            data["instalment_1_due"] = {
                "value": "21 January 2027",
                "confidence": 0.95,
                "page": 1,
                "snippet": "Instalment 1 due date: 21 January 2027",
            }
            data["currency"] = {
                "value": "GBP",
                "confidence": 0.99,
                "page": 1,
                "snippet": "Currency: GBP",
            }
            # Hallucination: plausible, but not in the document.
            data["instalment_2_amount"] = {
                "value": "£15,000.00",
                "confidence": 0.9,
                "page": 1,
                "snippet": "Instalment 2 amount: £15,000.00",
            }
        return schema(summary="Tuition invoice for MSc Finance.", **data)

    def transcribe(self, images: list[bytes]) -> VisionTranscript:
        return VisionTranscript(
            pages=[VisionPage(page=1, text="Payslip\nNet salary: AED 30,450.00")]
        )


def test_analyse_with_llm_drops_hallucinated_fields():
    result = pipeline.analyse(
        fixture("tuition_invoice_london.pdf"), "application/pdf", FakeLLM(), TODAY
    )
    names = {f["name"] for f in result.fields}
    assert result.doc_type == "tuition_invoice"  # heuristic is decisive; LLM not consulted
    assert result.classification_method == "heuristic"
    assert "instalment_2_amount" not in names
    assert {"total_amount", "instalment_1_amount", "instalment_1_due", "currency"} <= names
    assert result.model == "fake-llm"
    assert "1 field(s) dropped" in result.summary
    assert all(f["label"] and f["bbox"] for f in result.fields)
    assert [o["next_due_date"] for o in result.obligations] == ["2027-01-21"]


def test_analyse_without_llm_uses_rules():
    result = pipeline.analyse(fixture("rent_agreement_london.pdf"), "application/pdf", None, TODAY)
    assert result.model == "heuristic"
    assert result.ocr.method == "pdf_text"
    assert result.obligations[0]["amount"] == "1150.00"


def test_pack_unpack_suggestions_roundtrip():
    obs = [{"label": "Rent"}]
    inc = [{"label": "Salary", "kind": "salary"}]
    assert pipeline.unpack_suggestions(pipeline.pack_suggestions(obs, inc)) == (obs, inc)
