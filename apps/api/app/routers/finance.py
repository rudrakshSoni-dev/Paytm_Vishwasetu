from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import UserDep
from app.core.db import get_db
from app.fx.service import RatesUnavailableError
from app.schemas.finance import OverviewResponse
from app.services.overview import build_overview
from app.services.user_data import load_financials

router = APIRouter(prefix="/finance", tags=["finance"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


@router.get("/overview", response_model=OverviewResponse)
async def overview(user: UserDep, db: DbDep) -> OverviewResponse:
    data = await load_financials(db, user.id)
    try:
        payload = await build_overview(db, data)
    except RatesUnavailableError as exc:
        raise HTTPException(503, "Simulated FX rates are not seeded yet") from exc
    return OverviewResponse.model_validate(payload)
