from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import DecimalStr
from app.schemas.profile import IncomeIn, IncomeOut, ObligationIn, ObligationOut


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    mime_type: str
    size_bytes: int
    status: str
    doc_type: str | None
    ocr_method: str | None
    ocr_confidence: DecimalStr | None
    page_count: int | None
    error: str | None
    created_at: datetime


class DocumentListItem(DocumentOut):
    summary: str | None = None


class ExtractedFieldOut(BaseModel):
    name: str
    label: str
    value: str
    confidence: float
    page: int
    snippet: str
    bbox: list[float] | None = None


class ExtractionOut(BaseModel):
    id: UUID
    doc_type: str
    fields: list[ExtractedFieldOut]
    summary: str | None
    suggested_obligations: list[dict[str, Any]]
    suggested_incomes: list[dict[str, Any]]
    model: str | None
    confirmed_at: datetime | None


class DocumentDetail(BaseModel):
    document: DocumentOut
    extraction: ExtractionOut | None
    preview_url: str | None
    # Signed PNG renders of PDF pages (images use preview_url directly).
    page_urls: list[str] = []


class ConfirmRequest(BaseModel):
    obligations: list[ObligationIn] = Field(default_factory=list, max_length=24)
    incomes: list[IncomeIn] = Field(default_factory=list, max_length=8)


class ConfirmResponse(BaseModel):
    created_obligations: list[ObligationOut]
    created_incomes: list[IncomeOut] = Field(default_factory=list)
