"""Deterministic, idempotent reminder generation.

`build_drafts` is pure: given a user's state it returns the notifications that should exist.
`generate_for_user` persists them with ON CONFLICT DO NOTHING on (user_id, dedupe_key), so running
the job repeatedly never duplicates anything.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from app.finance.engine import expand_occurrences
from app.finance.types import Direction, ObligationInput

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

CROSS_BORDER = {Direction.INDIA_TO_ABROAD, Direction.ABROAD_TO_INDIA}
RESIDENCY_THRESHOLDS = (120, 182)
RESIDENCY_WARN_DAYS = 15
LRS_ALERT_SHARE = Decimal("0.8")
DOC_STALE_DAYS = 3
PENDING_DOCUMENT_STATUSES = ("extracted", "needs_review", "review")


@dataclass(frozen=True)
class Draft:
    kind: str
    title: str
    body: str
    dedupe_key: str
    link: str | None = None
    due_at: date | None = None


@dataclass
class Prefs:
    notify_obligations: bool = True
    notify_fx: bool = True
    notify_documents: bool = True
    fx_alert_threshold_pct: Decimal = Decimal("1.50")
    reminder_lead_days: int = 14


@dataclass
class PendingDocument:
    id: str
    filename: str
    created_at: datetime


@dataclass
class UserState:
    today: date
    prefs: Prefs
    obligations: list[ObligationInput] = field(default_factory=list)
    segment: str | None = None
    corridor_currency: str | None = None
    rate_now: Decimal | None = None
    rate_week_ago: Decimal | None = None
    lrs_used_usd: Decimal | None = None
    lrs_limit_usd: Decimal | None = None
    india_days: int | None = None
    pending_documents: list[PendingDocument] = field(default_factory=list)


def _money(amount: Decimal, currency: str) -> str:
    if currency == "INR":
        return f"₹{amount:,.0f}"
    return f"{currency} {amount:,.2f}"


def fiscal_year(d: date) -> str:
    start = d.year if d.month >= 4 else d.year - 1
    return f"FY{start}-{str(start + 1)[-2:]}"


def build_drafts(s: UserState) -> list[Draft]:
    out: list[Draft] = []
    p = s.prefs

    if p.notify_obligations:
        horizon = s.today + timedelta(days=p.reminder_lead_days)
        for ob in s.obligations:
            for due in expand_occurrences(ob, s.today, horizon):
                days = (due - s.today).days
                when = "today" if days == 0 else f"in {days} day{'s' if days != 1 else ''}"
                cross = Direction(ob.direction) in CROSS_BORDER
                out.append(
                    Draft(
                        kind="obligation_due",
                        title=f"{ob.label} due {due:%d %b}",
                        body=f"{_money(ob.amount, ob.currency)} falls due {when}."
                        + (" You can prepare a simulated payment now." if cross else ""),
                        link=f"/app/payments?obligation={ob.id}" if cross else "/app",
                        due_at=due,
                        dedupe_key=f"due:{ob.id}:{due.isoformat()}",
                    )
                )

    if (
        p.notify_fx
        and s.corridor_currency
        and s.corridor_currency != "INR"
        and s.rate_now
        and s.rate_week_ago
    ):
        move = ((s.rate_now / s.rate_week_ago - 1) * 100).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if abs(move) >= p.fx_alert_threshold_pct:
            ccy = s.corridor_currency
            exposure = sum(
                (
                    ob.amount * len(expand_occurrences(ob, s.today, s.today + timedelta(days=365)))
                    for ob in s.obligations
                    if ob.currency == ccy
                ),
                Decimal(0),
            )
            impact = (exposure * (s.rate_now - s.rate_week_ago)).quantize(Decimal(1))
            body = f"{ccy}/INR moved {move:+.2f}% in 7 days to ₹{s.rate_now:.2f} (simulated rate)."
            if exposure:
                body += (
                    f" Your next 12 months of {ccy} obligations now cost about "
                    f"{_money(abs(impact), 'INR')} {'more' if impact > 0 else 'less'} in rupees."
                )
            week = s.today.isocalendar()
            out.append(
                Draft(
                    kind="fx_alert",
                    title=f"{ccy}/INR {'up' if move > 0 else 'down'} {abs(move):.2f}% this week",
                    body=body,
                    link="/app/forex",
                    dedupe_key=f"fx:{ccy}:{week.year}-W{week.week:02d}",
                )
            )

    fy = fiscal_year(s.today)
    if (
        p.notify_obligations
        and s.lrs_used_usd is not None
        and s.lrs_limit_usd
        and s.segment != "nri"
    ):
        share = s.lrs_used_usd / s.lrs_limit_usd
        if share >= LRS_ALERT_SHARE:
            pct = int((share * 100).to_integral_value(rounding=ROUND_HALF_UP))
            level = "100" if share >= 1 else "80"
            out.append(
                Draft(
                    kind="compliance",
                    title=f"LRS usage at {pct}% for {fy}",
                    body=(
                        f"USD {s.lrs_used_usd:,.0f} of the USD {s.lrs_limit_usd:,.0f} annual "
                        "Liberalised Remittance Scheme limit is used (rule IN-LRS-LIMIT). "
                        "Plan remaining remittances carefully."
                    ),
                    link="/app/payments",
                    dedupe_key=f"lrs:{fy}:{level}",
                )
            )

    if p.notify_obligations and s.segment == "nri" and s.india_days is not None:
        for threshold in reversed(RESIDENCY_THRESHOLDS):
            if s.india_days >= threshold - RESIDENCY_WARN_DAYS:
                reached = s.india_days >= threshold
                out.append(
                    Draft(
                        kind="compliance",
                        title=(
                            f"{s.india_days} days in India — "
                            + (f"{threshold}-day mark reached" if reached else f"near {threshold}")
                        ),
                        body=(
                            f"You have spent {s.india_days} days in India in {fy}. The "
                            f"{threshold}-day mark matters for Indian tax residency "
                            "(rule IN-TAX-RESIDENCY). Review your residential status."
                        ),
                        link="/app",
                        dedupe_key=f"residency:{fy}:{threshold}",
                    )
                )
                break

    if p.notify_documents:
        cutoff = datetime.combine(s.today, datetime.min.time()) - timedelta(days=DOC_STALE_DAYS)
        for doc in s.pending_documents:
            created = doc.created_at.replace(tzinfo=None)
            if created <= cutoff:
                out.append(
                    Draft(
                        kind="document",
                        title=f"Confirm details from {doc.filename}",
                        body=(
                            "We extracted this document but you haven't confirmed the fields yet. "
                            "Nothing is added to your plan until you do."
                        ),
                        link="/app/documents",
                        dedupe_key=f"doc:{doc.id}:confirm",
                    )
                )
    return out


# --------------------------------------------------------------------------- persistence


async def load_state(db: AsyncSession, user_id: UUID, today: date) -> UserState:
    from sqlalchemy import select

    from app.fx import service as fx
    from app.models import Document, DocumentExtraction, UserSettings
    from app.rules.service import remittance_params
    from app.services.user_data import load_financials

    data = await load_financials(db, user_id)
    settings = await db.get(UserSettings, user_id)
    prefs = Prefs()
    if settings is not None:
        prefs = Prefs(
            notify_obligations=settings.notify_obligations,
            notify_fx=settings.notify_fx,
            notify_documents=settings.notify_documents,
            fx_alert_threshold_pct=settings.fx_alert_threshold_pct,
            reminder_lead_days=settings.reminder_lead_days,
        )
    profile = data.profile
    corridor = profile.base_currency if profile.base_currency not in (None, "INR") else None
    rate_now = rate_week = None
    if corridor:
        try:
            rate_now = (await fx.latest_rate(db, corridor, today)).inr_per_unit
            rate_week = (await fx.latest_rate(db, corridor, today - timedelta(days=7))).inr_per_unit
        except fx.RatesUnavailableError:
            rate_now = rate_week = None
    try:
        lrs_limit = (await remittance_params(db)).lrs_limit_usd
    except ValueError:
        lrs_limit = None

    confirmed = select(DocumentExtraction.document_id).where(
        DocumentExtraction.confirmed_at.is_not(None)
    )
    pending_rows = await db.execute(
        select(Document.id, Document.filename, Document.created_at).where(
            Document.user_id == user_id,
            Document.status.in_(PENDING_DOCUMENT_STATUSES),
            Document.id.not_in(confirmed),
        )
    )
    return UserState(
        today=today,
        prefs=prefs,
        obligations=data.obligation_inputs(),
        segment=profile.segment,
        corridor_currency=corridor,
        rate_now=rate_now,
        rate_week_ago=rate_week,
        lrs_used_usd=profile.lrs_used_this_fy_usd,
        lrs_limit_usd=lrs_limit,
        india_days=profile.india_days_this_fy,
        pending_documents=[
            PendingDocument(str(r.id), r.filename, r.created_at) for r in pending_rows
        ],
    )


async def persist(db: AsyncSession, user_id: UUID, drafts: list[Draft]) -> int:
    from sqlalchemy.dialects.postgresql import insert

    from app.models import Notification

    if not drafts:
        return 0
    stmt = (
        insert(Notification)
        .values(
            [
                {
                    "user_id": user_id,
                    "kind": d.kind,
                    "title": d.title,
                    "body": d.body,
                    "link": d.link,
                    "due_at": d.due_at,
                    "dedupe_key": d.dedupe_key,
                }
                for d in drafts
            ]
        )
        .on_conflict_do_nothing(index_elements=["user_id", "dedupe_key"])
        .returning(Notification.id)
    )
    created = len((await db.execute(stmt)).all())
    await db.commit()
    return created


async def generate_for_user(db: AsyncSession, user_id: UUID, today: date | None = None) -> int:
    state = await load_state(db, user_id, today or date.today())
    return await persist(db, user_id, build_drafts(state))


async def generate_for_all(db: AsyncSession, today: date | None = None) -> dict[str, int]:
    from sqlalchemy import select

    from app.models import Profile

    user_ids = list(await db.scalars(select(Profile.id).where(Profile.onboarding_completed)))
    created = 0
    for uid in user_ids:
        created += await generate_for_user(db, uid, today)
    return {"users": len(user_ids), "created": created}
