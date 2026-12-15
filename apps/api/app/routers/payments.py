"""Payment preparation. Everything here is a transparent simulation — no money ever moves."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import UserDep
from app.core.db import get_db
from app.fx.service import RatesUnavailableError
from app.models import PaymentIntent
from app.payments import service
from app.payments.state import InvalidTransitionError, PaymentStatus
from app.schemas.payments import (
    ConsentRequest,
    IntentOut,
    PaymentEventOut,
    QuoteOut,
    QuoteRequest,
)

router = APIRouter(prefix="/payments", tags=["payments"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


async def _out(db: AsyncSession, intent: PaymentIntent, with_events: bool = True) -> IntentOut:
    out = IntentOut.model_validate(intent)
    if with_events:
        out.events = [
            PaymentEventOut.model_validate(e) for e in await service.events(db, intent.id)
        ]
    return out


def _errors(exc: Exception) -> HTTPException:
    if isinstance(exc, service.NotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    if isinstance(exc, InvalidTransitionError | service.BlockedError):
        return HTTPException(status.HTTP_409_CONFLICT, str(exc))
    if isinstance(exc, RatesUnavailableError):
        return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Simulated FX rates not seeded")
    if isinstance(exc, ValueError):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    raise exc


@router.post("/quote", response_model=QuoteOut)
async def quote(body: QuoteRequest, user: UserDep, db: DbDep) -> QuoteOut:
    try:
        return (await service.prepare_quote(db, user.id, body)).out
    except Exception as exc:
        raise _errors(exc) from exc


@router.post("/intents", response_model=IntentOut, status_code=status.HTTP_201_CREATED)
async def create_intent(body: QuoteRequest, user: UserDep, db: DbDep) -> IntentOut:
    try:
        intent = await service.create_intent(db, user.id, body)
    except Exception as exc:
        raise _errors(exc) from exc
    return await _out(db, intent)


@router.get("/intents", response_model=list[IntentOut])
async def list_intents(user: UserDep, db: DbDep) -> list[IntentOut]:
    return [await _out(db, i, with_events=False) for i in await service.list_intents(db, user.id)]


@router.get("/intents/{intent_id}", response_model=IntentOut)
async def get_intent(intent_id: UUID, user: UserDep, db: DbDep) -> IntentOut:
    try:
        intent = await service.get_intent(db, user.id, intent_id)
    except Exception as exc:
        raise _errors(exc) from exc
    return await _out(db, intent)


@router.post("/intents/{intent_id}/consent", response_model=IntentOut)
async def consent(intent_id: UUID, body: ConsentRequest, user: UserDep, db: DbDep) -> IntentOut:
    try:
        intent = await service.consent(db, user.id, intent_id, body.text_version)
    except Exception as exc:
        raise _errors(exc) from exc
    return await _out(db, intent)


@router.post("/intents/{intent_id}/submit", response_model=IntentOut)
async def submit(intent_id: UUID, user: UserDep, db: DbDep) -> IntentOut:
    try:
        intent = await service.transition(db, user.id, intent_id, PaymentStatus.SIMULATED_SUBMITTED)
    except Exception as exc:
        raise _errors(exc) from exc
    return await _out(db, intent)


@router.post("/intents/{intent_id}/cancel", response_model=IntentOut)
async def cancel(intent_id: UUID, user: UserDep, db: DbDep) -> IntentOut:
    try:
        intent = await service.transition(db, user.id, intent_id, PaymentStatus.CANCELLED)
    except Exception as exc:
        raise _errors(exc) from exc
    return await _out(db, intent)
