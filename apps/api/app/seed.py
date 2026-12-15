"""Idempotent seed: regulatory rules + simulated FX rates.

    uv run python -m app.seed

FX rows cover ~730 days back and 365 days forward from today, so "latest rate on or before today"
keeps working as days pass without re-seeding. All rows are flagged is_simulated=True.
"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta

from sqlalchemy.dialects.postgresql import insert

from app.core.corridors import CURRENCIES
from app.fx.synthetic import EPOCH_END, generate_series
from app.rules.seed_data import RULES

BACK_DAYS = 730
FORWARD_DAYS = 365
BATCH = 1000


async def seed_rules(session) -> int:  # type: ignore[no-untyped-def]
    from app.models import RegulatoryRule

    stmt = insert(RegulatoryRule).values(RULES)
    cols = {c: stmt.excluded[c] for c in RULES[0] if c != "id"}
    await session.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=cols))
    return len(RULES)


async def seed_fx(session, today: date | None = None) -> int:  # type: ignore[no-untyped-def]
    from app.models import FxRate

    today = today or date.today()
    end = min(today + timedelta(days=FORWARD_DAYS), EPOCH_END)
    days = (end - today).days + BACK_DAYS
    rows = [
        {"currency": c, "date": p.date, "inr_per_unit": p.inr_per_unit, "is_simulated": True}
        for c in CURRENCIES
        for p in generate_series(c, end, days).points
    ]
    for i in range(0, len(rows), BATCH):
        stmt = insert(FxRate).values(rows[i : i + BATCH])
        await session.execute(
            stmt.on_conflict_do_update(
                index_elements=["currency", "date"],
                set_={"inr_per_unit": stmt.excluded.inr_per_unit, "is_simulated": True},
            )
        )
    return len(rows)


async def main() -> None:
    from app.core.db import SessionLocal, engine

    async with SessionLocal() as session:
        n_rules = await seed_rules(session)
        n_fx = await seed_fx(session)
        await session.commit()
    await engine.dispose()
    print(f"Seeded {n_rules} regulatory rules and {n_fx} simulated FX rows.")


if __name__ == "__main__":
    asyncio.run(main())
