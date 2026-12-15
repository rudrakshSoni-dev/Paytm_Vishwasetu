from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.rules.service import list_rules, rule_to_dict
from app.schemas.rules import RuleOut, RulesResponse

router = APIRouter(prefix="/rules", tags=["rules"])


@router.get("", response_model=RulesResponse)
async def rules(
    db: Annotated[AsyncSession, Depends(get_db)],
    category: Annotated[str | None, Query(max_length=32)] = None,
    jurisdiction: Annotated[str | None, Query(max_length=2)] = None,
) -> RulesResponse:
    rows = await list_rules(db, category, jurisdiction)
    return RulesResponse(rules=[RuleOut(**rule_to_dict(r)) for r in rows])
