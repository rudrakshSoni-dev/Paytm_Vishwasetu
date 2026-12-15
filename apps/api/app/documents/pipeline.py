"""Document intelligence pipeline: OCR → classify → extract → verify provenance → map."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.documents import heuristics
from app.documents.llm import DocumentLLM, default_llm
from app.documents.mapping import suggest
from app.documents.ocr import OcrPage, OcrResult, OcrUnavailableError, run_ocr
from app.documents.provenance import verify_fields
from app.documents.specs import DOC_TYPES, FIELDS, field_label

log = logging.getLogger(__name__)

TESSERACT_MIN_CONFIDENCE = 60.0
HEURISTIC_DECISIVE = 0.75


@dataclass
class Analysis:
    ocr: OcrResult
    doc_type: str
    classification_method: str
    fields: list[dict[str, Any]]
    rejected: list[dict[str, Any]]
    summary: str
    obligations: list[dict[str, Any]]
    incomes: list[dict[str, Any]]
    model: str
    notes: list[str] = field(default_factory=list)


def _vision_ocr(ocr: OcrResult, llm: DocumentLLM) -> OcrResult:
    transcript = llm.transcribe(ocr.images)
    pages = [OcrPage(number=p.page, text=p.text) for p in transcript.pages]
    return OcrResult(
        method="vision", pages=pages, confidence=None, page_count=ocr.page_count, images=ocr.images
    )


def ensure_text(data: bytes, mime: str, llm: DocumentLLM | None) -> OcrResult:
    ocr = run_ocr(data, mime)
    weak = ocr.method == "none" or (
        ocr.method == "tesseract" and (ocr.confidence or 0) < TESSERACT_MIN_CONFIDENCE
    )
    if weak and llm is not None and ocr.images:
        return _vision_ocr(ocr, llm)
    if ocr.method == "none":
        raise OcrUnavailableError(
            "This file needs OCR, but neither Tesseract nor a Gemini key is configured."
        )
    return ocr


def classify(ocr: OcrResult, llm: DocumentLLM | None) -> tuple[str, str]:
    doc_type, confidence = heuristics.classify_heuristic(ocr.plain_text)
    if confidence >= HEURISTIC_DECISIVE or llm is None:
        return doc_type, "heuristic"
    try:
        result = llm.classify(ocr.text)
        if result.doc_type in DOC_TYPES:
            return result.doc_type, "llm"
    except Exception as exc:  # keep the deterministic answer if the model call fails
        log.warning("document.classify_failed: %s", exc)
    return doc_type, "heuristic"


def extract(doc_type: str, ocr: OcrResult, llm: DocumentLLM | None) -> tuple[list[dict], str, str]:
    """Returns (raw fields, summary, model). Fields are verified afterwards."""
    if not FIELDS.get(doc_type):
        return [], "Unrecognised document; no fields extracted.", "none"
    if llm is not None:
        try:
            parsed = llm.extract(doc_type, ocr.text)
            data = parsed.model_dump()
            summary = str(data.pop("summary", "") or "")
            fields = [
                {"name": name, **fv}
                for name, fv in data.items()
                if isinstance(fv, dict) and fv.get("value") not in (None, "")
            ]
            return fields, summary, llm.model
        except Exception as exc:
            log.warning("document.extract_failed: %s", exc)
    fields = heuristics.extract_heuristic(doc_type, ocr)
    return (
        fields,
        f"{doc_type.replace('_', ' ').capitalize()} read with rule-based extraction.",
        "heuristic",
    )


def analyse(
    data: bytes,
    mime: str,
    llm: DocumentLLM | None,
    today: date | None = None,
    base_currency: str | None = None,
) -> Analysis:
    ocr = ensure_text(data, mime, llm)
    doc_type, cls_method = classify(ocr, llm)
    raw, summary, model = extract(doc_type, ocr, llm)
    verified, rejected = verify_fields(raw, ocr)
    for f in verified:
        f["label"] = field_label(doc_type, f["name"])
    obligations, incomes = suggest(doc_type, verified, today or date.today(), base_currency)
    notes = []
    if rejected:
        notes.append(f"{len(rejected)} field(s) dropped: value not found in the document text.")
    return Analysis(
        ocr=ocr,
        doc_type=doc_type,
        classification_method=cls_method,
        fields=[
            {
                k: f.get(k)
                for k in ("name", "label", "value", "confidence", "page", "snippet", "bbox")
            }
            for f in verified
        ],
        rejected=rejected,
        summary=" ".join([summary, *notes]).strip(),
        obligations=obligations,
        incomes=incomes,
        model=model,
        notes=notes,
    )


# --------------------------------------------------------------------------- persistence

INCOME_MARKER = "_kind"


def pack_suggestions(obligations: list[dict], incomes: list[dict]) -> list[dict]:
    """DocumentExtraction has one JSONB suggestions column; incomes carry a marker key."""
    return [*obligations, *({**i, INCOME_MARKER: "income"} for i in incomes)]


def unpack_suggestions(items: list[dict] | None) -> tuple[list[dict], list[dict]]:
    obligations, incomes = [], []
    for item in items or []:
        if item.get(INCOME_MARKER) == "income":
            incomes.append({k: v for k, v in item.items() if k != INCOME_MARKER})
        else:
            obligations.append(item)
    return obligations, incomes


async def process_document(document_id: UUID, llm: DocumentLLM | None = None) -> None:
    """Background task: runs with its own DB session; never raises."""
    from starlette.concurrency import run_in_threadpool

    from app.core.db import SessionLocal
    from app.documents import storage
    from app.models import Document, DocumentExtraction, Profile

    async with SessionLocal() as db:
        doc = await db.get(Document, document_id)
        if doc is None:
            return
        doc.status = "processing"
        await db.commit()
        try:
            data = await storage.download(doc.storage_path)
            profile = await db.get(Profile, doc.user_id)
            model = llm if llm is not None else default_llm()
            result = await run_in_threadpool(
                analyse,
                data,
                doc.mime_type,
                model,
                None,
                profile.base_currency if profile else None,
            )
            doc.doc_type = result.doc_type
            doc.ocr_method = result.ocr.method
            doc.ocr_confidence = (
                Decimal(str(result.ocr.confidence)) if result.ocr.confidence is not None else None
            )
            doc.page_count = result.ocr.page_count
            await _store_page_previews(doc.storage_path, data, doc.mime_type)
            doc.status = "extracted"
            doc.error = None
            db.add(
                DocumentExtraction(
                    document_id=doc.id,
                    user_id=doc.user_id,
                    doc_type=result.doc_type,
                    fields=result.fields,
                    summary=result.summary,
                    suggested_obligations=pack_suggestions(result.obligations, result.incomes),
                    model=result.model,
                )
            )
        except Exception as exc:
            log.exception("document.process_failed")
            doc.status = "failed"
            doc.error = str(exc)[:500]
        await db.commit()


PREVIEW_PAGES = 4


def page_preview_path(storage_path: str, page: int) -> str:
    return f"{storage_path.rsplit('/', 1)[0]}/pages/{page}.png"


async def _store_page_previews(storage_path: str, data: bytes, mime: str) -> None:
    """PDF pages rendered to PNG so the review UI can overlay provenance boxes on them."""
    if mime != "application/pdf":
        return
    from starlette.concurrency import run_in_threadpool

    from app.documents import storage
    from app.documents.ocr import render_pdf_pages

    pages = await run_in_threadpool(render_pdf_pages, data, 110, PREVIEW_PAGES)
    for i, png in enumerate(pages, start=1):
        await storage.upload(page_preview_path(storage_path, i), png, "image/png")


def utcnow() -> datetime:
    return datetime.now(UTC)
