"""Multi-agent planner endpoints. Runs stream over SSE; history and audit are plain JSON."""

import json
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.agents.runner import Event, stream_new_run, stream_resume
from app.core.auth import UserDep
from app.core.db import get_db
from app.core.ratelimit import limiter
from app.models import AgentAuditLog, AgentRun
from app.schemas.agents import (
    AuditEntry,
    ResumeRequest,
    RunDetail,
    RunRequest,
    RunSummary,
    RunWithAudit,
)

router = APIRouter(prefix="/agents", tags=["agents"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


def _sse(events: AsyncIterator[Event]) -> EventSourceResponse:
    async def gen():  # type: ignore[no-untyped-def]
        async for name, data in events:
            yield {"event": name, "data": json.dumps(data, default=str)}

    return EventSourceResponse(
        gen(), headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
    )


@router.post("/run")
@limiter.limit("10/minute")
async def run(request: Request, body: RunRequest, user: UserDep) -> EventSourceResponse:
    return _sse(stream_new_run(user.id, body.query, body.thread_id))


async def _owned_run(db: AsyncSession, user_id: UUID, run_id: UUID) -> AgentRun:
    run = await db.get(AgentRun, run_id)
    if run is None or run.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found")
    return run


@router.post("/runs/{run_id}/resume")
@limiter.limit("20/minute")
async def resume(
    request: Request, run_id: UUID, body: ResumeRequest, user: UserDep, db: DbDep
) -> EventSourceResponse:
    run = await _owned_run(db, user.id, run_id)
    if run.status != "awaiting_approval":
        raise HTTPException(status.HTTP_409_CONFLICT, f"Run is {run.status}, not awaiting approval")
    thread_id = (run.route or {}).get("thread_id") or f"run-{run.id}"
    return _sse(stream_resume(user.id, run.id, thread_id, run.query, body.approved_action_ids))


@router.get("/runs", response_model=list[RunSummary])
async def list_runs(user: UserDep, db: DbDep) -> list[RunSummary]:
    rows = await db.scalars(
        select(AgentRun)
        .where(AgentRun.user_id == user.id)
        .order_by(AgentRun.created_at.desc())
        .limit(20)
    )
    return [RunSummary.model_validate(r, from_attributes=True) for r in rows]


@router.get("/runs/{run_id}", response_model=RunWithAudit)
async def get_run(run_id: UUID, user: UserDep, db: DbDep) -> RunWithAudit:
    run = await _owned_run(db, user.id, run_id)
    audit = await db.scalars(
        select(AgentAuditLog).where(AgentAuditLog.run_id == run.id).order_by(AgentAuditLog.id)
    )
    return RunWithAudit(
        run=RunDetail.model_validate(run, from_attributes=True),
        audit=[AuditEntry.model_validate(a, from_attributes=True) for a in audit],
    )
