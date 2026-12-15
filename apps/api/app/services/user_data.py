"""Loading a user's financial picture from the DB and mapping it to finance-engine inputs."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.types import Direction, Frequency, IncomeInput, ObligationInput
from app.models import IncomeSource, Obligation, Profile, UserSettings


@dataclass
class UserFinancials:
    profile: Profile
    obligations: list[Obligation]
    incomes: list[IncomeSource]

    @property
    def base_currency(self) -> str:
        return self.profile.base_currency or "INR"

    def obligation_inputs(self) -> list[ObligationInput]:
        return [
            ObligationInput(
                id=str(o.id),
                label=o.label,
                category=o.category,
                amount=o.amount,
                currency=o.currency,
                frequency=Frequency(o.frequency),
                next_due_date=o.next_due_date,
                direction=Direction(o.direction),
                end_date=o.end_date,
            )
            for o in self.obligations
            if o.active
        ]

    def income_inputs(self) -> list[IncomeInput]:
        return [
            IncomeInput(
                label=i.label,
                amount=i.amount,
                currency=i.currency,
                frequency=Frequency(i.frequency),
                location=i.location,
            )
            for i in self.incomes
        ]


async def ensure_profile(db: AsyncSession, user_id: UUID) -> Profile:
    """The auth trigger creates profiles, but be resilient if a row is missing."""
    profile = await db.get(Profile, user_id)
    if profile is None:
        profile = Profile(id=user_id)
        db.add(profile)
        if await db.get(UserSettings, user_id) is None:
            db.add(UserSettings(user_id=user_id))
        await db.commit()
        await db.refresh(profile)
    return profile


async def load_financials(db: AsyncSession, user_id: UUID) -> UserFinancials:
    profile = await ensure_profile(db, user_id)
    obligations = (
        await db.scalars(
            select(Obligation)
            .where(Obligation.user_id == user_id)
            .order_by(Obligation.next_due_date)
        )
    ).all()
    incomes = (
        await db.scalars(
            select(IncomeSource)
            .where(IncomeSource.user_id == user_id)
            .order_by(IncomeSource.created_at)
        )
    ).all()
    return UserFinancials(profile=profile, obligations=list(obligations), incomes=list(incomes))
