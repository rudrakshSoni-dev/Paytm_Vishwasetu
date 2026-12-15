from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class RunRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    thread_id: str | None = Field(default=None, max_length=80)


class ResumeRequest(BaseModel):
    approved_action_ids: list[str] = Field(default_factory=list, max_length=10)


class RunSummary(BaseModel):
    id: UUID
    query: str
    intent: str | None
    status: str
    created_at: datetime


class RunDetail(BaseModel):
    id: UUID
    query: str
    intent: str | None
    status: str
    route: dict[str, Any] | None
    result: dict[str, Any] | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class AuditEntry(BaseModel):
    node: str
    event: str
    model: str | None
    latency_ms: int | None
    tokens_in: int | None
    tokens_out: int | None
    input: dict[str, Any] | None
    output: dict[str, Any] | None
    created_at: datetime


class RunWithAudit(BaseModel):
    run: RunDetail
    audit: list[AuditEntry]
