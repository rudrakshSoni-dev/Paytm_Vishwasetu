"""Async lookups over regulatory_rules.

Agents and the finance engine read rules only through here.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from sqlalchemy import select

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.finance.types import RemittanceRuleParams
    from app.models import RegulatoryRule


def rule_to_dict(rule: RegulatoryRule) -> dict[str, Any]:
    return {
        "id": rule.id,
        "jurisdiction": rule.jurisdiction,
        "category": rule.category,
        "title": rule.title,
        "summary": rule.summary,
        "parameters": rule.parameters,
        "source_name": rule.source_name,
        "source_url": rule.source_url,
        "effective_from": rule.effective_from,
        "verify_with_ad_bank": rule.verify_with_ad_bank,
        "last_reviewed": rule.last_reviewed,
    }


async def list_rules(
    db: AsyncSession, category: str | None = None, jurisdiction: str | None = None
) -> list[RegulatoryRule]:
    from app.models import RegulatoryRule

    stmt = select(RegulatoryRule).order_by(RegulatoryRule.jurisdiction, RegulatoryRule.id)
    if category:
        stmt = stmt.where(RegulatoryRule.category == category)
    if jurisdiction:
        stmt = stmt.where(RegulatoryRule.jurisdiction == jurisdiction.upper())
    return list((await db.scalars(stmt)).all())


async def get_rule(db: AsyncSession, rule_id: str) -> RegulatoryRule | None:
    from app.models import RegulatoryRule

    return await db.get(RegulatoryRule, rule_id)


async def get_rules(db: AsyncSession, rule_ids: Sequence[str]) -> dict[str, RegulatoryRule]:
    from app.models import RegulatoryRule

    rows = await db.scalars(select(RegulatoryRule).where(RegulatoryRule.id.in_(list(rule_ids))))
    return {r.id: r for r in rows}


async def remittance_params(db: AsyncSession) -> RemittanceRuleParams:
    """Engine parameters built from the live rule rows."""
    from app.finance.engine import RULE_GST, RULE_LRS, RULE_NRO, RULE_TCS, rule_params_from_rules

    rules = await get_rules(db, [RULE_LRS, RULE_TCS, RULE_GST, RULE_NRO])
    return rule_params_from_rules(rule_to_dict(r) for r in rules.values())
