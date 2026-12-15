"""Profile, obligations and income sources: the user's financial picture."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import UserDep
from app.core.corridors import COUNTRY_TO_CURRENCY
from app.core.db import get_db
from app.models import IncomeSource, Obligation
from app.schemas.profile import (
    IncomeIn,
    IncomeOut,
    MeResponse,
    ObligationIn,
    ObligationOut,
    ObligationPatch,
    ProfileOut,
    ProfileUpdate,
)
from app.services.user_data import ensure_profile, load_financials

router = APIRouter(tags=["profile"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


def _profile_out(profile, email: str | None) -> ProfileOut:  # type: ignore[no-untyped-def]
    out = ProfileOut.model_validate(profile)
    out.email = email
    return out


@router.get("/me", response_model=MeResponse)
async def me(user: UserDep, db: DbDep) -> MeResponse:
    data = await load_financials(db, user.id)
    return MeResponse(
        profile=_profile_out(data.profile, user.email),
        obligations=[ObligationOut.model_validate(o) for o in data.obligations],
        incomes=[IncomeOut.model_validate(i) for i in data.incomes],
    )


@router.patch("/me/profile", response_model=ProfileOut)
async def update_profile(body: ProfileUpdate, user: UserDep, db: DbDep) -> ProfileOut:
    profile = await ensure_profile(db, user.id)
    patch = body.model_dump(exclude_unset=True)
    for key, value in patch.items():
        setattr(profile, key, value)
    # The base currency always follows the country of residence.
    if "residence_country" in patch and profile.residence_country:
        profile.base_currency = COUNTRY_TO_CURRENCY.get(profile.residence_country, "INR")
        if not profile.savings_currency:
            profile.savings_currency = profile.base_currency
    await db.commit()
    await db.refresh(profile)
    return _profile_out(profile, user.email)


# --------------------------------------------------------------------------- obligations


@router.get("/obligations", response_model=list[ObligationOut])
async def list_obligations(user: UserDep, db: DbDep) -> list[ObligationOut]:
    rows = await db.scalars(
        select(Obligation).where(Obligation.user_id == user.id).order_by(Obligation.next_due_date)
    )
    return [ObligationOut.model_validate(o) for o in rows]


@router.post("/obligations", response_model=ObligationOut, status_code=status.HTTP_201_CREATED)
async def create_obligation(body: ObligationIn, user: UserDep, db: DbDep) -> ObligationOut:
    ob = Obligation(user_id=user.id, source="manual", **body.model_dump())
    db.add(ob)
    await db.commit()
    await db.refresh(ob)
    return ObligationOut.model_validate(ob)


@router.put("/obligations", response_model=list[ObligationOut])
async def replace_manual_obligations(
    body: list[ObligationIn], user: UserDep, db: DbDep
) -> list[ObligationOut]:
    """Onboarding saves the whole manual list at once; document-sourced items are kept."""
    existing = await db.scalars(
        select(Obligation).where(Obligation.user_id == user.id, Obligation.source == "manual")
    )
    for ob in existing:
        await db.delete(ob)
    created = [Obligation(user_id=user.id, source="manual", **o.model_dump()) for o in body]
    db.add_all(created)
    await db.commit()
    return await list_obligations(user, db)


async def _owned_obligation(db: AsyncSession, user_id: UUID, ob_id: UUID) -> Obligation:
    ob = await db.get(Obligation, ob_id)
    if ob is None or ob.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Obligation not found")
    return ob


@router.patch("/obligations/{ob_id}", response_model=ObligationOut)
async def update_obligation(
    ob_id: UUID, body: ObligationPatch, user: UserDep, db: DbDep
) -> ObligationOut:
    ob = await _owned_obligation(db, user.id, ob_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(ob, key, value)
    await db.commit()
    await db.refresh(ob)
    return ObligationOut.model_validate(ob)


@router.delete("/obligations/{ob_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_obligation(ob_id: UUID, user: UserDep, db: DbDep) -> Response:
    ob = await _owned_obligation(db, user.id, ob_id)
    await db.delete(ob)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- incomes


@router.get("/incomes", response_model=list[IncomeOut])
async def list_incomes(user: UserDep, db: DbDep) -> list[IncomeOut]:
    rows = await db.scalars(select(IncomeSource).where(IncomeSource.user_id == user.id))
    return [IncomeOut.model_validate(i) for i in rows]


@router.put("/incomes", response_model=list[IncomeOut])
async def replace_incomes(body: list[IncomeIn], user: UserDep, db: DbDep) -> list[IncomeOut]:
    existing = await db.scalars(select(IncomeSource).where(IncomeSource.user_id == user.id))
    for row in existing:
        await db.delete(row)
    db.add_all([IncomeSource(user_id=user.id, **i.model_dump()) for i in body])
    await db.commit()
    return await list_incomes(user, db)
