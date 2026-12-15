"""DB-bound orchestration of simulated payments: quotes, intents, consent, lazy progression."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.engine import money, remittance_quote
from app.finance.types import Purpose, RemittanceQuote, Scheme
from app.fx.service import latest_rate
from app.models import (
    Consent,
    Document,
    DocumentExtraction,
    Obligation,
    PaymentEvent,
    PaymentIntent,
)
from app.payments import compliance as cmp
from app.payments.selection import default_purpose, select_scheme
from app.payments.state import EVENT_NOTES, PaymentStatus, assert_transition, progression
from app.rules.service import get_rules, remittance_params
from app.schemas.payments import QuoteOut, QuoteRequest
from app.services.user_data import ensure_profile

ALL_RULES = [
    cmp.RULE_LRS,
    cmp.RULE_TCS,
    cmp.RULE_GST,
    cmp.RULE_A2,
    cmp.RULE_15CA,
    cmp.RULE_NRO,
    cmp.RULE_NRE_NRO_TAX,
]
DEFAULT_SPREAD_BPS = 50


class NotFoundError(LookupError):
    pass


class BlockedError(RuntimeError):
    pass


@dataclass
class PreparedQuote:
    quote: RemittanceQuote
    out: QuoteOut
    compliance: dict[str, Any]
    obligation: Obligation | None


async def _owned(db: AsyncSession, model: type, user_id: UUID, row_id: UUID) -> Any:
    row = await db.get(model, row_id)
    if row is None or row.user_id != user_id:
        raise NotFoundError(f"{model.__name__} not found")
    return row


async def _purpose_document(
    db: AsyncSession, user_id: UUID, purpose: Purpose
) -> cmp.PurposeDocument | None:
    types = cmp.purpose_document_types(purpose)
    if not types:
        return None
    row = (
        await db.execute(
            select(Document.id, Document.filename, DocumentExtraction.doc_type)
            .join(DocumentExtraction, DocumentExtraction.document_id == Document.id)
            .where(
                Document.user_id == user_id,
                DocumentExtraction.confirmed_at.is_not(None),
                DocumentExtraction.doc_type.in_(sorted(types)),
            )
            .order_by(DocumentExtraction.confirmed_at.desc())
            .limit(1)
        )
    ).first()
    return cmp.PurposeDocument(str(row.id), row.filename, row.doc_type) if row else None


async def prepare_quote(db: AsyncSession, user_id: UUID, body: QuoteRequest) -> PreparedQuote:
    profile = await ensure_profile(db, user_id)
    obligation = (
        await _owned(db, Obligation, user_id, body.obligation_id) if body.obligation_id else None
    )
    scheme = select_scheme(body.direction, profile.segment)
    purpose = body.purpose or default_purpose(
        obligation.category if obligation else None,
        body.direction,
        profile.funding_sources,
        profile.segment,
    )

    rate = await latest_rate(db, body.currency)
    usd = await latest_rate(db, "USD")
    params = await remittance_params(db)
    used_usd = (profile.lrs_used_this_fy_usd or Decimal(0)) if scheme == Scheme.LRS else Decimal(0)

    quote = remittance_quote(
        amount_foreign=body.amount_foreign,
        currency=body.currency,
        mid_rate=rate.inr_per_unit,
        usd_inr_rate=usd.inr_per_unit,
        params=params,
        scheme=scheme,
        purpose=purpose,
        spread_bps=Decimal(body.spread_bps if body.spread_bps is not None else DEFAULT_SPREAD_BPS),
        used_this_fy_inr=used_usd * usd.inr_per_unit,
        used_this_fy_usd=used_usd,
    )

    rules = await get_rules(db, ALL_RULES)
    part_a = rules.get(cmp.RULE_15CA)
    threshold = (
        Decimal(str(part_a.parameters["part_a_threshold_inr"]))
        if part_a and "part_a_threshold_inr" in (part_a.parameters or {})
        else None
    )
    checklist = cmp.build_checklist(
        quote,
        known_rule_ids=set(rules),
        purpose_document=await _purpose_document(db, user_id, Purpose(quote.purpose)),
        part_a_threshold_inr=threshold,
    )
    return PreparedQuote(quote, quote_out(quote, rate.date.isoformat()), checklist, obligation)


def quote_out(quote: RemittanceQuote, as_of: str) -> QuoteOut:
    return QuoteOut(
        currency=quote.currency,
        amount_foreign=quote.amount_foreign,
        mid_rate=quote.mid_rate,
        applied_rate=quote.applied_rate,
        effective_rate=quote.effective_rate,
        spread_bps=quote.spread_bps,
        converted_inr=quote.converted_inr,
        markup_inr=quote.markup_inr,
        fee_inr=quote.fee_inr,
        gst_inr=quote.gst_inr,
        tcs_inr=money(quote.tcs_inr),
        tcs_creditable=quote.tcs_creditable,
        total_inr=quote.total_inr,
        lines=[
            {"key": ln.key, "label": ln.label, "amount_inr": ln.amount_inr, "rule_id": ln.rule_id}
            for ln in quote.lines
        ],
        limit={
            "limit_usd": quote.limit_usd,
            "used_usd_before": quote.used_usd_before,
            "amount_usd": quote.amount_usd,
            "headroom_usd_after": quote.headroom_usd_after,
            "within_limit": quote.within_limit,
        },
        warnings=quote.warnings,
        rule_ids=quote.rule_ids,
        scheme=quote.scheme.value,
        purpose=quote.purpose.value,
        rate_as_of=as_of,
    )


def _event(
    intent: PaymentIntent, status: PaymentStatus, at: datetime | None = None
) -> PaymentEvent:
    ev = PaymentEvent(
        intent_id=intent.id, user_id=intent.user_id, status=status.value, note=EVENT_NOTES[status]
    )
    if at is not None:
        ev.created_at = at
    return ev


async def create_intent(db: AsyncSession, user_id: UUID, body: QuoteRequest) -> PaymentIntent:
    prepared = await prepare_quote(db, user_id, body)
    intent = PaymentIntent(
        user_id=user_id,
        obligation_id=body.obligation_id,
        purpose=prepared.quote.purpose.value,
        direction=body.direction,
        currency=body.currency,
        amount_foreign=prepared.quote.amount_foreign,
        amount_inr=prepared.quote.total_inr,
        quote=prepared.out.model_dump(mode="json"),
        compliance=prepared.compliance,
        status=PaymentStatus.DRAFT.value,
        simulated=True,
    )
    db.add(intent)
    await db.flush()
    db.add(_event(intent, PaymentStatus.DRAFT))
    for target in (PaymentStatus.QUOTED, PaymentStatus.COMPLIANCE_CHECKED):
        intent.status = assert_transition(intent.status, target).value
        db.add(_event(intent, target))
    await db.commit()
    await db.refresh(intent)
    return intent


def quote_hash(quote: dict[str, Any] | None) -> str:
    return hashlib.sha256(json.dumps(quote or {}, sort_keys=True).encode()).hexdigest()


async def consent(
    db: AsyncSession, user_id: UUID, intent_id: UUID, text_version: str
) -> PaymentIntent:
    intent: PaymentIntent = await _owned(db, PaymentIntent, user_id, intent_id)
    assert_transition(intent.status, PaymentStatus.CONSENTED)
    if (intent.compliance or {}).get("blocking"):
        raise BlockedError("Compliance checklist has blocking items")
    record = Consent(
        user_id=user_id,
        kind="payment_simulation",
        text_version=text_version,
        payload={
            "intent_id": str(intent.id),
            "quote_hash": quote_hash(intent.quote),
            "amount_foreign": str(intent.amount_foreign),
            "currency": intent.currency,
            "total_inr": str(intent.amount_inr),
            "simulated": True,
        },
    )
    db.add(record)
    await db.flush()
    intent.consent_id = record.id
    intent.status = PaymentStatus.CONSENTED.value
    db.add(_event(intent, PaymentStatus.CONSENTED))
    await db.commit()
    await db.refresh(intent)
    return intent


async def transition(
    db: AsyncSession, user_id: UUID, intent_id: UUID, target: PaymentStatus
) -> PaymentIntent:
    intent: PaymentIntent = await _owned(db, PaymentIntent, user_id, intent_id)
    intent.status = assert_transition(intent.status, target).value
    db.add(_event(intent, target))
    await db.commit()
    await db.refresh(intent)
    return intent


async def events(db: AsyncSession, intent_id: UUID) -> list[PaymentEvent]:
    rows = await db.scalars(
        select(PaymentEvent)
        .where(PaymentEvent.intent_id == intent_id)
        .order_by(PaymentEvent.created_at, PaymentEvent.id)
    )
    return list(rows)


async def advance(db: AsyncSession, intent: PaymentIntent, now: datetime | None = None) -> bool:
    """Apply the simulated partner's progress since submission. Returns True if anything changed."""
    if intent.status not in (
        PaymentStatus.SIMULATED_SUBMITTED,
        PaymentStatus.SIMULATED_PROCESSING,
    ):
        return False
    submitted_at = await db.scalar(
        select(PaymentEvent.created_at)
        .where(
            PaymentEvent.intent_id == intent.id,
            PaymentEvent.status == PaymentStatus.SIMULATED_SUBMITTED.value,
        )
        .limit(1)
    )
    if submitted_at is None:
        return False
    steps = progression(intent.status, submitted_at, now or datetime.now(UTC))
    for status, at in steps:
        intent.status = assert_transition(intent.status, status).value
        db.add(_event(intent, status, at))
    if steps:
        await db.commit()
        await db.refresh(intent)
    return bool(steps)


async def get_intent(db: AsyncSession, user_id: UUID, intent_id: UUID) -> PaymentIntent:
    intent: PaymentIntent = await _owned(db, PaymentIntent, user_id, intent_id)
    await advance(db, intent)
    return intent


async def list_intents(db: AsyncSession, user_id: UUID) -> list[PaymentIntent]:
    rows = list(
        await db.scalars(
            select(PaymentIntent)
            .where(PaymentIntent.user_id == user_id)
            .order_by(PaymentIntent.created_at.desc())
        )
    )
    for intent in rows:
        await advance(db, intent)
    return rows
