from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import UserDep
from app.core.config import get_settings
from app.core.db import get_db
from app.models import Notification
from app.notifications.cron import verify_cron_secret
from app.notifications.generate import generate_for_all, generate_for_user
from app.schemas.notifications import JobOut, NotificationOut, RefreshOut

router = APIRouter(tags=["notifications"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


@router.get("/notifications", response_model=list[NotificationOut])
async def list_notifications(user: UserDep, db: DbDep) -> list[NotificationOut]:
    # Idempotent (deduped per key), so reminders stay current even without the hourly cron.
    await generate_for_user(db, user.id)
    rows = await db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.due_at)
        .limit(200)
    )
    return [NotificationOut.model_validate(n) for n in rows]


@router.post("/notifications/refresh", response_model=RefreshOut)
async def refresh(user: UserDep, db: DbDep) -> RefreshOut:
    return RefreshOut(created=await generate_for_user(db, user.id))


@router.post("/notifications/read-all", status_code=status.HTTP_204_NO_CONTENT)
async def read_all(user: UserDep, db: DbDep) -> Response:
    await db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
async def mark_read(notification_id: UUID, user: UserDep, db: DbDep) -> NotificationOut:
    n = await db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found")
    if n.read_at is None:
        n.read_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(n)
    return NotificationOut.model_validate(n)


@router.post("/internal/jobs/reminders", response_model=JobOut, include_in_schema=False)
async def reminders_job(db: DbDep, x_cron_secret: Annotated[str | None, Header()] = None) -> JobOut:
    verify_cron_secret(x_cron_secret, get_settings().cron_secret)
    return JobOut(**await generate_for_all(db))
