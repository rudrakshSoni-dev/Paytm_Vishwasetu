"""Document intelligence: upload → OCR + structured extraction → user-confirmed obligations."""

import contextlib
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import UserDep
from app.core.config import get_settings
from app.core.db import get_db
from app.core.ratelimit import limiter
from app.documents import storage
from app.documents.pipeline import (
    PREVIEW_PAGES,
    page_preview_path,
    process_document,
    unpack_suggestions,
)
from app.documents.validation import UploadError, safe_filename, validate_upload
from app.models import Document, DocumentExtraction, IncomeSource, Obligation
from app.schemas.documents import (
    ConfirmRequest,
    ConfirmResponse,
    DocumentDetail,
    DocumentListItem,
    DocumentOut,
    ExtractionOut,
)
from app.schemas.profile import IncomeOut, ObligationOut

router = APIRouter(prefix="/documents", tags=["documents"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


async def _owned(db: AsyncSession, user_id: UUID, doc_id: UUID) -> Document:
    doc = await db.get(Document, doc_id)
    if doc is None or doc.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return doc


async def _latest_extraction(db: AsyncSession, doc_id: UUID) -> DocumentExtraction | None:
    return await db.scalar(
        select(DocumentExtraction)
        .where(DocumentExtraction.document_id == doc_id)
        .order_by(DocumentExtraction.created_at.desc())
        .limit(1)
    )


def _extraction_out(ex: DocumentExtraction) -> ExtractionOut:
    obligations, incomes = unpack_suggestions(ex.suggested_obligations)
    return ExtractionOut(
        id=ex.id,
        doc_type=ex.doc_type,
        fields=ex.fields,  # type: ignore[arg-type]
        summary=ex.summary,
        suggested_obligations=obligations,
        suggested_incomes=incomes,
        model=ex.model,
        confirmed_at=ex.confirmed_at,
    )


@router.post("", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("20/minute")
async def upload_document(
    request: Request,
    background: BackgroundTasks,
    user: UserDep,
    db: DbDep,
    file: Annotated[UploadFile, File()],
) -> DocumentOut:
    settings = get_settings()
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    try:
        mime = validate_upload(data, settings.max_upload_mb)
    except UploadError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc

    doc_id = uuid4()
    filename = safe_filename(file.filename)
    path = f"{user.id}/{doc_id}/{filename}"
    try:
        await storage.upload(path, data, mime)
    except storage.StorageError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not store the document") from exc

    doc = Document(
        id=doc_id,
        user_id=user.id,
        filename=filename,
        mime_type=mime,
        size_bytes=len(data),
        storage_path=path,
        status="processing",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    background.add_task(process_document, doc.id)
    return DocumentOut.model_validate(doc)


@router.get("", response_model=list[DocumentListItem])
async def list_documents(user: UserDep, db: DbDep) -> list[DocumentListItem]:
    docs = (
        await db.scalars(
            select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc())
        )
    ).all()
    summaries: dict[UUID, str | None] = {}
    if docs:
        rows = await db.execute(
            select(DocumentExtraction.document_id, DocumentExtraction.summary)
            .where(DocumentExtraction.document_id.in_([d.id for d in docs]))
            .order_by(DocumentExtraction.created_at)
        )
        summaries = {doc_id: summary for doc_id, summary in rows}
    return [
        DocumentListItem(**DocumentOut.model_validate(d).model_dump(), summary=summaries.get(d.id))
        for d in docs
    ]


@router.get("/{doc_id}", response_model=DocumentDetail)
async def get_document(doc_id: UUID, user: UserDep, db: DbDep) -> DocumentDetail:
    doc = await _owned(db, user.id, doc_id)
    ex = await _latest_extraction(db, doc.id)
    page_urls: list[str] = []
    if doc.mime_type == "application/pdf" and doc.status in ("extracted", "confirmed"):
        for n in range(1, min(doc.page_count or 1, PREVIEW_PAGES) + 1):
            url = await storage.signed_url(page_preview_path(doc.storage_path, n), 600)
            if url:
                page_urls.append(url)
    return DocumentDetail(
        document=DocumentOut.model_validate(doc),
        extraction=_extraction_out(ex) if ex else None,
        preview_url=await storage.signed_url(doc.storage_path, 600),
        page_urls=page_urls,
    )


@router.post("/{doc_id}/confirm", response_model=ConfirmResponse)
async def confirm_document(
    doc_id: UUID, body: ConfirmRequest, user: UserDep, db: DbDep
) -> ConfirmResponse:
    doc = await _owned(db, user.id, doc_id)
    ex = await _latest_extraction(db, doc.id)
    if ex is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "The document has not been extracted yet")
    if ex.confirmed_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This document was already confirmed")

    obligations = [
        Obligation(user_id=user.id, source="document", source_document_id=doc.id, **o.model_dump())
        for o in body.obligations
    ]
    incomes = [IncomeSource(user_id=user.id, **i.model_dump()) for i in body.incomes]
    db.add_all([*obligations, *incomes])
    ex.confirmed_at = datetime.now(UTC)
    doc.status = "confirmed"
    await db.commit()
    for row in [*obligations, *incomes]:
        await db.refresh(row)
    return ConfirmResponse(
        created_obligations=[ObligationOut.model_validate(o) for o in obligations],
        created_incomes=[IncomeOut.model_validate(i) for i in incomes],
    )


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(doc_id: UUID, user: UserDep, db: DbDep) -> Response:
    doc = await _owned(db, user.id, doc_id)
    # The row goes regardless; an orphaned storage object is not user-visible.
    with contextlib.suppress(Exception):
        await storage.delete(doc.storage_path)
        for n in range(1, PREVIEW_PAGES + 1):
            await storage.delete(page_preview_path(doc.storage_path, n))
    await db.execute(delete(DocumentExtraction).where(DocumentExtraction.document_id == doc.id))
    await db.delete(doc)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
