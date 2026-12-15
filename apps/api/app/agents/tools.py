"""Deterministic tools the agents call. Every number an agent can mention comes from here.

`AgentTools` is the seam between the graph and the data layer: production uses
`DbAgentTools` (one short-lived DB session per call, so parallel branches never share a
session); tests inject an in-memory fake.
"""

from __future__ import annotations

import dataclasses
import enum
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Protocol

from app.core.logging import redact


def jsonable(x: Any) -> Any:
    """Decimals → str, dates → ISO, dataclasses/enums unwrapped: safe for JSONB and SSE."""
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return jsonable(dataclasses.asdict(x))
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, list | tuple | set):
        return [jsonable(v) for v in x]
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, datetime | date):
        return x.isoformat()
    if isinstance(x, enum.Enum):
        return x.value
    if isinstance(x, uuid.UUID):
        return str(x)
    return x


class AgentTools(Protocol):
    async def profile_snapshot(self) -> dict[str, Any]: ...
    async def overview(self) -> dict[str, Any]: ...
    async def documents(self) -> list[dict[str, Any]]: ...
    async def fx_snapshot(self, currency: str) -> dict[str, Any]: ...
    async def remittance_quote(
        self, currency: str, amount_foreign: Decimal, scheme: str, purpose: str
    ) -> dict[str, Any]: ...
    async def rules(self) -> dict[str, dict[str, Any]]: ...
    async def execute_actions(self, actions: list[dict[str, Any]]) -> list[dict[str, Any]]: ...
    async def audit(self, entry: dict[str, Any]) -> None: ...


class DbAgentTools:
    def __init__(self, user_id: uuid.UUID, run_id: uuid.UUID):
        self.user_id = user_id
        self.run_id = run_id

    @staticmethod
    def _session():  # type: ignore[no-untyped-def]
        from app.core.db import SessionLocal

        return SessionLocal()

    async def profile_snapshot(self) -> dict[str, Any]:
        from app.services.user_data import load_financials

        async with self._session() as db:
            data = await load_financials(db, self.user_id)
        p = data.profile
        return jsonable(
            {
                "segment": p.segment,
                "residence_country": p.residence_country,
                "residence_city": p.residence_city,
                "base_currency": data.base_currency,
                "institution": p.institution,
                "course_end": p.course_end,
                "funding_sources": p.funding_sources or [],
                "has_nre": p.has_nre,
                "has_nro": p.has_nro,
                "india_days_this_fy": p.india_days_this_fy,
                "savings_balance": p.savings_balance,
                "savings_currency": p.savings_currency,
                "lrs_used_this_fy_usd": p.lrs_used_this_fy_usd,
                "obligations": [
                    {
                        "id": str(o.id),
                        "label": o.label,
                        "category": o.category,
                        "amount": o.amount,
                        "currency": o.currency,
                        "frequency": o.frequency,
                        "next_due_date": o.next_due_date,
                        "direction": o.direction,
                        "source": o.source,
                    }
                    for o in data.obligations
                    if o.active
                ],
                "incomes": [
                    {
                        "label": i.label,
                        "kind": i.kind,
                        "amount": i.amount,
                        "currency": i.currency,
                        "frequency": i.frequency,
                    }
                    for i in data.incomes
                ],
            }
        )

    async def overview(self) -> dict[str, Any]:
        from app.services.overview import build_overview
        from app.services.user_data import load_financials

        async with self._session() as db:
            data = await load_financials(db, self.user_id)
            return jsonable(await build_overview(db, data))

    async def documents(self) -> list[dict[str, Any]]:
        from sqlalchemy import select

        from app.models import Document, DocumentExtraction

        async with self._session() as db:
            docs = (
                await db.scalars(
                    select(Document)
                    .where(Document.user_id == self.user_id)
                    .order_by(Document.created_at.desc())
                    .limit(20)
                )
            ).all()
            out = []
            for d in docs:
                ex = (
                    await db.scalars(
                        select(DocumentExtraction)
                        .where(DocumentExtraction.document_id == d.id)
                        .order_by(DocumentExtraction.created_at.desc())
                        .limit(1)
                    )
                ).first()
                out.append(
                    {
                        "id": str(d.id),
                        "doc_type": d.doc_type or (ex.doc_type if ex else None),
                        "status": d.status,
                        "ocr_confidence": d.ocr_confidence,
                        "uploaded": d.created_at,
                        "confirmed": bool(ex and ex.confirmed_at),
                        "summary": ex.summary if ex else None,
                        "fields": [
                            {k: f.get(k) for k in ("name", "value", "confidence")}
                            for f in (ex.fields if ex else [])
                        ],
                    }
                )
        return jsonable(redact(out))

    async def fx_snapshot(self, currency: str) -> dict[str, Any]:
        from app.fx import service as fx
        from app.fx.synthetic import historical_replay, monte_carlo_bands

        async with self._session() as db:
            latest = await fx.latest_rate(db, currency)
            points = await fx.series(db, currency, 30)
        bands = monte_carlo_bands(currency, latest.inr_per_unit, 90, n_paths=2000)
        at = {p.day: p for p in bands.points}
        replay = historical_replay(currency, latest.date, 365, 30)
        return jsonable(
            {
                "currency": currency,
                "rate": latest.inr_per_unit,
                "as_of": latest.date,
                "change_30d_pct": fx.change_pct(points),
                "bands": {
                    str(d): {"p5": at[d].p5, "p50": at[d].p50, "p95": at[d].p95}
                    for d in (30, 60, 90)
                },
                "replay_30d": {
                    "worst_pct": replay.worst_pct,
                    "best_pct": replay.best_pct,
                    "median_pct": replay.median_pct,
                },
                "simulated": True,
            }
        )

    async def remittance_quote(
        self, currency: str, amount_foreign: Decimal, scheme: str, purpose: str
    ) -> dict[str, Any]:
        from app.finance.engine import remittance_quote
        from app.fx import service as fx
        from app.models import Profile
        from app.rules.service import remittance_params

        async with self._session() as db:
            mid = await fx.latest_rate(db, currency)
            usd = await fx.latest_rate(db, "USD")
            params = await remittance_params(db)
            profile = await db.get(Profile, self.user_id)
        used_usd = (profile.lrs_used_this_fy_usd if profile else None) or Decimal(0)
        quote = remittance_quote(
            amount_foreign=amount_foreign,
            currency=currency,
            mid_rate=mid.inr_per_unit,
            usd_inr_rate=usd.inr_per_unit,
            params=params,
            scheme=scheme,
            purpose=purpose,
            used_this_fy_usd=used_usd,
            used_this_fy_inr=used_usd * usd.inr_per_unit,
        )
        return jsonable(quote)

    async def rules(self) -> dict[str, dict[str, Any]]:
        from app.rules.service import list_rules, rule_to_dict

        async with self._session() as db:
            rows = await list_rules(db)
        return {r.id: jsonable(rule_to_dict(r)) for r in rows}

    async def execute_actions(self, actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        from app.models import Notification, PaymentIntent

        results = []
        async with self._session() as db:
            for a in actions:
                p = a.get("payload", {})
                if a["type"] in ("reminder", "document_request"):
                    db.add(
                        Notification(
                            user_id=self.user_id,
                            kind="reminder" if a["type"] == "reminder" else "document",
                            title=a["title"][:200],
                            body=a["description"],
                            link=p.get("link"),
                            due_at=date.fromisoformat(p["due_date"]) if p.get("due_date") else None,
                            dedupe_key=f"agent:{self.run_id}:{a['id']}"[:120],
                        )
                    )
                    results.append({"id": a["id"], "type": a["type"], "status": "created"})
                elif a["type"] == "payment_draft":
                    intent = PaymentIntent(
                        user_id=self.user_id,
                        obligation_id=uuid.UUID(p["obligation_id"])
                        if p.get("obligation_id")
                        else None,
                        purpose=p.get("purpose", "other"),
                        direction=p["direction"],
                        currency=p["currency"],
                        amount_foreign=Decimal(str(p["amount"])),
                        status="draft",
                        simulated=True,
                    )
                    db.add(intent)
                    await db.flush()
                    results.append(
                        {
                            "id": a["id"],
                            "type": a["type"],
                            "status": "created",
                            "intent_id": str(intent.id),
                        }
                    )
            await db.commit()
        return results

    async def audit(self, entry: dict[str, Any]) -> None:
        from app.models import AgentAuditLog

        async with self._session() as db:
            db.add(
                AgentAuditLog(
                    run_id=self.run_id,
                    user_id=self.user_id,
                    node=entry["node"],
                    event=entry["event"],
                    model=entry.get("model"),
                    prompt_hash=entry.get("prompt_hash"),
                    input=redact(jsonable(entry.get("input"))),
                    output=redact(jsonable(entry.get("output"))),
                    tool_calls=jsonable(entry.get("tool_calls")),
                    latency_ms=entry.get("latency_ms"),
                    tokens_in=entry.get("tokens_in"),
                    tokens_out=entry.get("tokens_out"),
                )
            )
            await db.commit()


def due_within(item_date: str, days: int, today: date | None = None) -> bool:
    today = today or date.today()
    return date.fromisoformat(item_date) <= today + timedelta(days=days)
