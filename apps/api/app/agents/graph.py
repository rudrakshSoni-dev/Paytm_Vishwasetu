"""VishwaSetu multi-agent graph.

    START → orchestrator ─Send─┬→ profile ─────┐
                               ├→ document ────┤
                               ├→ forex ───────┼→ planning → action → approval → END
                               └→ compliance ──┘

The orchestrator classifies the question into a structured RoutePlan and fans out in
parallel to the specialists it needs. Specialists call deterministic tools only. Planning
writes the narrative, which must pass number grounding. Action proposes follow-ups, and
approval pauses with `interrupt()` until the user approves them.
"""

from __future__ import annotations

import contextlib
import json
import operator
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from app.agents.contracts import (
    ActionSelection,
    ComplianceAssessment,
    PlanNarrative,
    RoutePlan,
)
from app.agents.grounding import check_grounding, collect_facts
from app.agents.llm import LLM, LLMResult
from app.agents.tools import AgentTools, jsonable

SPECIALISTS = ("profile", "document", "forex", "compliance")
SUPPORTED_CCY = {"USD", "GBP", "CAD", "AUD", "AED", "EUR"}
SIMULATED_NOTE = (
    "_Figures use simulated FX rates and deterministic calculations. No money has moved._"
)


def _merge_results(left: dict[str, Any] | None, right: dict[str, Any] | None) -> dict[str, Any]:
    if right and right.get("__reset__"):
        return {k: v for k, v in right.items() if k != "__reset__"}
    return {**(left or {}), **(right or {})}


class VishwaState(TypedDict, total=False):
    query: str
    route: dict[str, Any]
    results: Annotated[dict[str, Any], _merge_results]
    answer: dict[str, Any] | None
    proposed_actions: list[dict[str, Any]]
    executed_actions: list[dict[str, Any]]
    trail: Annotated[list[str], operator.add]


@dataclass
class Deps:
    tools: AgentTools
    llm: LLM
    today: date = field(default_factory=date.today)


@dataclass
class NodeOutcome:
    update: dict[str, Any]
    summary: str
    data: dict[str, Any] | None = None


@dataclass
class NodeCtx:
    """Per-node recorder for LLM calls and tool calls, flushed to the audit log."""

    deps: Deps
    llm_calls: list[LLMResult[Any]] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    async def tool(self, name: str, fn: Callable[..., Awaitable[Any]], *args: Any) -> Any:
        t0 = time.perf_counter()
        out = await fn(*args)
        self.tool_calls.append(
            {
                "tool": name,
                "args": jsonable(list(args)),
                "ms": int((time.perf_counter() - t0) * 1000),
            }
        )
        return out

    async def ask(self, role: str, system: str, user: str, schema: type[Any]) -> Any:
        res = await self.deps.llm.parse(role=role, system=system, user=user, schema=schema)
        self.llm_calls.append(res)
        return res.parsed


STARTED = {
    "orchestrator": "Reading your question and choosing specialists",
    "profile": "Loading your profile and obligations",
    "document": "Checking your uploaded documents",
    "forex": "Pulling simulated rates and scenario bands",
    "compliance": "Matching your situation to the rule register",
    "planning": "Computing the plan and writing it up",
    "action": "Preparing follow-up actions",
}


def _emit(event: str, data: dict[str, Any]) -> None:
    # Outside a streaming run (e.g. a direct invoke) there is no writer.
    with contextlib.suppress(RuntimeError):
        get_stream_writer()({"event": event, "data": jsonable(data)})


def _traced(name: str, deps: Deps, fn: Callable[[VishwaState, NodeCtx], Awaitable[NodeOutcome]]):
    async def node(state: VishwaState) -> dict[str, Any]:
        _emit("node", {"node": name, "status": "started", "summary": STARTED[name]})
        ctx = NodeCtx(deps)
        t0 = time.perf_counter()
        outcome = await fn(state, ctx)
        latency = int((time.perf_counter() - t0) * 1000)
        last = ctx.llm_calls[-1] if ctx.llm_calls else None
        await deps.tools.audit(
            {
                "node": name,
                "event": "completed",
                "model": last.model if last else None,
                "prompt_hash": last.prompt_hash if last else None,
                "input": {"query": state.get("query"), "route": state.get("route")},
                "output": {"summary": outcome.summary, "data": outcome.data},
                "tool_calls": ctx.tool_calls,
                "latency_ms": latency,
                "tokens_in": sum(c.tokens_in or 0 for c in ctx.llm_calls) or None,
                "tokens_out": sum(c.tokens_out or 0 for c in ctx.llm_calls) or None,
            }
        )
        _emit(
            "node",
            {
                "node": name,
                "status": "completed",
                "summary": outcome.summary,
                "data": outcome.data,
                "latency_ms": latency,
            },
        )
        return {**outcome.update, "trail": [name]}

    node.__name__ = name
    return node


# --------------------------------------------------------------------------- orchestrator

ROUTER_SYSTEM = """You are the orchestrator of VishwaSetu, a cross-border financial planner for
Indian students abroad and NRIs. Classify the user's question and pick the specialist agents
needed. Specialists:
- profile: the user's obligations, income, savings, runway (deterministic engine)
- document: uploaded documents and their extracted fields
- forex: simulated exchange rates, scenario bands, remittance cost quotes
- compliance: Indian and destination-country rules (LRS, TCS, GST, forms, residency, work hours)
Set currency/amount_foreign ONLY if the user explicitly states them. Never invent amounts."""


def _orchestrator(deps: Deps):
    async def run(state: VishwaState, ctx: NodeCtx) -> NodeOutcome:
        snap = await ctx.tool("profile_snapshot", deps.tools.profile_snapshot)
        user = json.dumps(
            {
                "question": state["query"],
                "segment": snap.get("segment"),
                "base_currency": snap.get("base_currency"),
                "residence_country": snap.get("residence_country"),
            }
        )
        plan: RoutePlan = await ctx.ask("router", ROUTER_SYSTEM, user, RoutePlan)

        agents = [a for a in dict.fromkeys(plan.agents) if a in SPECIALISTS]
        required = {
            "payment_planning": {"forex", "compliance"},
            "fx_timing": {"forex"},
            "compliance_check": {"compliance"},
            "document_review": {"document"},
        }.get(plan.intent, set())
        agents = [
            "profile",
            *[a for a in SPECIALISTS if a != "profile" and (a in agents or a in required)],
        ]

        # An amount is only kept if it literally appears in the user's question.
        amount = None
        if plan.amount_foreign:
            nums, _ = collect_facts(state["query"])
            if Decimal(str(plan.amount_foreign)).normalize() in {n.normalize() for n in nums}:
                amount = str(plan.amount_foreign)
        currency = plan.currency if plan.currency in SUPPORTED_CCY else None

        route = {
            "intent": plan.intent,
            "agents": agents,
            "rationale": plan.rationale,
            "currency": currency,
            "amount_foreign": amount,
            "purpose": plan.purpose,
            "segment": snap.get("segment"),
            "base_currency": snap.get("base_currency"),
        }
        _emit(
            "route",
            {
                "intent": plan.intent,
                "agents": [*agents, "planning", "action"],
                "rationale": plan.rationale,
            },
        )
        return NodeOutcome(
            update={"route": route},
            summary=f"Routing to {', '.join(agents)}, then planning",
            data={"intent": plan.intent, "agents": agents},
        )

    return run


def _fan_out(state: VishwaState) -> list[Send]:
    return [Send(a, state) for a in state["route"]["agents"]]


# --------------------------------------------------------------------------- specialists


def _compact_overview(ov: dict[str, Any]) -> dict[str, Any]:
    return {
        "as_of": ov.get("as_of"),
        "base_currency": ov.get("base_currency"),
        "cashflow": ov.get("cashflow"),
        "upcoming": (ov.get("upcoming") or [])[:8],
        "exposure": ov.get("exposure"),
        "flows": ov.get("flows"),
        "lrs": ov.get("lrs"),
        "rates": ov.get("rates"),
    }


def _profile(deps: Deps):
    async def run(state: VishwaState, ctx: NodeCtx) -> NodeOutcome:
        snap = await ctx.tool("profile_snapshot", deps.tools.profile_snapshot)
        ov = await ctx.tool("overview", deps.tools.overview)
        gaps = []
        if not snap.get("incomes"):
            gaps.append("No income sources recorded")
        if not snap.get("savings_balance"):
            gaps.append("Savings balance not set")
        if snap.get("segment") == "nri" and snap.get("india_days_this_fy") is None:
            gaps.append("Days in India this financial year not set")
        if snap.get("segment") == "student" and snap.get("lrs_used_this_fy_usd") is None:
            gaps.append("LRS amount already remitted this year not set")
        n_ob, n_in = len(snap.get("obligations", [])), len(snap.get("incomes", []))
        return NodeOutcome(
            update={
                "results": {
                    "profile": {"snapshot": snap, "overview": _compact_overview(ov), "gaps": gaps}
                }
            },
            summary=f"Loaded {n_ob} obligations · {n_in} income sources",
            data={"obligations": n_ob, "incomes": n_in, "gaps": gaps},
        )

    return run


def _document(deps: Deps):
    async def run(state: VishwaState, ctx: NodeCtx) -> NodeOutcome:
        docs = await ctx.tool("documents", deps.tools.documents)
        confirmed = sum(1 for d in docs if d.get("confirmed"))
        return NodeOutcome(
            update={"results": {"document": {"documents": docs}}},
            summary=f"{len(docs)} documents on file · {confirmed} confirmed",
            data={"documents": len(docs), "confirmed": confirmed},
        )

    return run


def _forex_currencies(route: dict[str, Any], ov: dict[str, Any] | None) -> list[str]:
    if route.get("currency"):
        return [route["currency"]]
    out: list[str] = []
    base = route.get("base_currency")
    if base in SUPPORTED_CCY:
        out.append(base)
    for e in (ov or {}).get("exposure", []):
        if e["currency"] in SUPPORTED_CCY and e["currency"] not in out:
            out.append(e["currency"])
    return out[:2] or ["USD"]


def _forex(deps: Deps):
    async def run(state: VishwaState, ctx: NodeCtx) -> NodeOutcome:
        from app.fx.synthetic import shock_scenario

        route = state["route"]
        ov = await ctx.tool("overview", deps.tools.overview)
        snapshots = {}
        for ccy in _forex_currencies(route, ov):
            snapshots[ccy] = await ctx.tool("fx_snapshot", deps.tools.fx_snapshot, ccy)

        # What a 5% rupee move does to the next 12 months of foreign-currency obligations.
        shocks = []
        for e in ov.get("exposure", []):
            if e["currency"] in snapshots:
                s = shock_scenario(
                    e["currency"],
                    Decimal(e["amount_foreign_12m"]),
                    Decimal(snapshots[e["currency"]]["rate"]),
                    Decimal(5),
                )
                shocks.append(
                    jsonable(
                        {
                            "currency": e["currency"],
                            "shock_pct": 5,
                            "base_inr": s.base_inr,
                            "delta_inr": s.delta_inr,
                        }
                    )
                )

        quote = None
        if route.get("currency") and route.get("amount_foreign"):
            nri = route.get("segment") == "nri"
            purpose = route.get("purpose") or ("family_maintenance" if nri else "education")
            quote = await ctx.tool(
                "remittance_quote",
                deps.tools.remittance_quote,
                route["currency"],
                Decimal(route["amount_foreign"]),
                "inbound" if nri else "lrs",
                purpose,
            )

        main = next(iter(snapshots.values()))
        b90 = main["bands"]["90"]
        summary = (
            f"{main['currency']}/INR {Decimal(main['rate']):.2f} (simulated) · "
            f"90-day band {Decimal(b90['p5']):.2f}–{Decimal(b90['p95']):.2f}"
        )
        return NodeOutcome(
            update={
                "results": {"forex": {"snapshots": snapshots, "shocks": shocks, "quote": quote}}
            },
            summary=summary,
            data={"currencies": list(snapshots), "quote": bool(quote)},
        )

    return run


COMPLIANCE_SYSTEM = """You are VishwaSetu's compliance agent. You may ONLY cite rules from the
register you are given, by their exact id. For each rule relevant to the user's question and
situation, say whether it applies and why, in plain language. Quote thresholds only as they
appear in the rule parameters. If the register does not cover something, say the user should
confirm with their authorised dealer bank. Never invent rules."""


def _compliance(deps: Deps):
    async def run(state: VishwaState, ctx: NodeCtx) -> NodeOutcome:
        register = await ctx.tool("rules", deps.tools.rules)
        snap = await ctx.tool("profile_snapshot", deps.tools.profile_snapshot)
        checks: list[dict[str, Any]] = []

        # Deterministic checks first; the LLM explains, it does not decide thresholds.
        res_rule = register.get("IN-TAX-RESIDENCY")
        days = snap.get("india_days_this_fy")
        if snap.get("segment") == "nri" and res_rule and days is not None:
            primary = int(res_rule["parameters"].get("primary_days", 0))
            checks.append(
                {
                    "rule_id": "IN-TAX-RESIDENCY",
                    "india_days": days,
                    "primary_days": primary,
                    "at_or_above_primary": days >= primary,
                }
            )
        lrs_rule = register.get("IN-LRS-LIMIT")
        if snap.get("segment") == "student" and lrs_rule:
            limit = Decimal(str(lrs_rule["parameters"].get("limit_usd", 0)))
            used = Decimal(str(snap.get("lrs_used_this_fy_usd") or 0))
            checks.append(
                {
                    "rule_id": "IN-LRS-LIMIT",
                    "used_usd": str(used),
                    "limit_usd": str(limit),
                    "headroom_usd": str(limit - used),
                }
            )

        catalogue = [
            {
                "id": r["id"],
                "jurisdiction": r["jurisdiction"],
                "title": r["title"],
                "summary": r["summary"],
                "parameters": r["parameters"],
            }
            for r in register.values()
        ]
        user = json.dumps(
            {
                "question": state["query"],
                "segment": snap.get("segment"),
                "residence_country": snap.get("residence_country"),
                "deterministic_checks": checks,
                "register": catalogue,
            },
            default=str,
        )
        assessment: ComplianceAssessment = await ctx.ask(
            "reasoning", COMPLIANCE_SYSTEM, user, ComplianceAssessment
        )

        kept, dropped = [], []
        for f in assessment.findings:
            (kept if f.rule_id in register else dropped).append(f)
        citations = [
            {
                "rule_id": f.rule_id,
                "title": register[f.rule_id]["title"],
                "source_url": register[f.rule_id]["source_url"],
            }
            for f in kept
            if f.applies
        ]
        return NodeOutcome(
            update={
                "results": {
                    "compliance": {
                        "findings": [f.model_dump() for f in kept],
                        "summary": assessment.summary,
                        "checks": checks,
                        "citations": citations,
                        "dropped_rule_ids": [f.rule_id for f in dropped],
                        "rule_parameters": {
                            c["rule_id"]: register[c["rule_id"]]["parameters"] for c in citations
                        },
                    }
                }
            },
            summary=f"{len(citations)} rules apply"
            + (f" · {len(dropped)} uncited claims removed" if dropped else ""),
            data={
                "cited": [c["rule_id"] for c in citations],
                "dropped": [f.rule_id for f in dropped],
            },
        )

    return run


# --------------------------------------------------------------------------- planning

PLANNING_SYSTEM = """You are VishwaSetu's planning agent. Answer the user's question using ONLY
the FACTS provided (outputs of deterministic tools). Rules:
- Every number you write must appear in FACTS (you may round or write ₹/lakh forms).
- Never compute new numbers, never estimate, never invent rates, fees or rules.
- Mention that rates are simulated when you cite a rate.
- Refer to rules by their id in brackets, e.g. [IN-LRS-LIMIT].
- Be direct and warm; Indian users abroad; concise markdown."""


def _figures(results: dict[str, Any], route: dict[str, Any]) -> list[dict[str, Any]]:
    figs: list[dict[str, Any]] = []
    ov = results.get("profile", {}).get("overview") or {}
    cf = ov.get("cashflow") or {}
    base = ov.get("base_currency", "")
    if cf:
        figs.append({"label": "Monthly surplus", "value": cf["monthly_surplus"], "unit": base})
        if cf.get("runway_months"):
            figs.append({"label": "Runway", "value": cf["runway_months"], "unit": "months"})
        figs.append(
            {"label": "Due in next 90 days", "value": cf["upcoming_90d_total"], "unit": base}
        )
    fx = results.get("forex") or {}
    if fx.get("quote"):
        q = fx["quote"]
        figs.append(
            {
                "label": f"Total cost ({q['currency']} {q['amount_foreign']})",
                "value": q["total_inr"],
                "unit": "INR",
            }
        )
        if Decimal(q["tcs_inr"]) > 0:
            figs.append({"label": "TCS (creditable)", "value": q["tcs_inr"], "unit": "INR"})
    for ccy, s in (fx.get("snapshots") or {}).items():
        figs.append({"label": f"{ccy}/INR (simulated)", "value": s["rate"], "unit": "INR"})
    if route.get("segment") == "student" and ov.get("lrs"):
        figs.append({"label": "LRS headroom", "value": ov["lrs"]["headroom_usd"], "unit": "USD"})
    return figs[:6]


def _fallback_text(results: dict[str, Any], figures: list[dict[str, Any]]) -> PlanNarrative:
    lines = [f"- **{f['label']}:** {f['value']} {f['unit']}" for f in figures]
    comp = results.get("compliance") or {}
    for c in comp.get("citations", []):
        lines.append(f"- Rule [{c['rule_id']}]: {c['title']}")
    upcoming = (results.get("profile", {}).get("overview") or {}).get("upcoming") or []
    steps = [f"Prepare {u['label']} due {u['due_date']}" for u in upcoming[:2]]
    return PlanNarrative(
        headline="Here is what your numbers show.",
        body_markdown="\n".join(lines) or "No figures available yet.",
        next_steps=steps,
    )


def _render(n: PlanNarrative) -> str:
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(n.next_steps[:3], 1))
    parts = [f"**{n.headline}**", n.body_markdown]
    if steps:
        parts.append(f"**Next steps**\n\n{steps}")
    return "\n\n".join(parts)


def _planning(deps: Deps):
    async def run(state: VishwaState, ctx: NodeCtx) -> NodeOutcome:
        results = state.get("results", {})
        route = state["route"]
        figures = _figures(results, route)
        facts = {"results": results, "figures": figures, "today": deps.today.isoformat()}
        user = json.dumps(
            {"question": state["query"], "intent": route["intent"], "FACTS": facts}, default=str
        )

        narrative: PlanNarrative = await ctx.ask("reasoning", PLANNING_SYSTEM, user, PlanNarrative)
        text = _render(narrative)
        report = check_grounding(text, facts, state["query"])
        attempts = 1
        if not report.ok:
            feedback = (
                f"{user}\n\nYour previous answer used numbers not present in FACTS: "
                f"{', '.join(report.unsupported)}. Rewrite using only numbers from FACTS."
            )
            narrative = await ctx.ask("reasoning", PLANNING_SYSTEM, feedback, PlanNarrative)
            text = _render(narrative)
            report = check_grounding(text, facts, state["query"])
            attempts = 2
        verified_by = "llm"
        if not report.ok:
            text = _render(_fallback_text(results, figures))
            report = check_grounding(text, facts, state["query"])
            verified_by = "template"

        answer = {
            "text": f"{text}\n\n{SIMULATED_NOTE}",
            "numbers_verified": report.ok,
            "citations": (results.get("compliance") or {}).get("citations", []),
            "figures": figures,
        }
        _emit("answer", answer)
        return NodeOutcome(
            update={"answer": answer},
            summary=(
                f"Plan written · {len(report.checked)} numbers checked against tool results"
                + (" · used deterministic template" if verified_by == "template" else "")
            ),
            data={
                "attempts": attempts,
                "verified_by": verified_by,
                "unsupported": report.unsupported,
            },
        )

    return run


# --------------------------------------------------------------------------- action

ACTION_SYSTEM = """You are VishwaSetu's action agent. From the candidate actions, choose at most
3 that directly help with the user's question. Choose none if nothing fits. Return ids only
from the candidate list."""

PURPOSE_BY_CATEGORY = {
    "tuition": "education",
    "family_support": "family_maintenance",
    "insurance": "medical",
}


def _candidates(
    results: dict[str, Any], route: dict[str, Any], today: date
) -> list[dict[str, Any]]:
    ov = results.get("profile", {}).get("overview") or {}
    docs = (results.get("document") or {}).get("documents") or []
    snap = results.get("profile", {}).get("snapshot") or {}
    out: list[dict[str, Any]] = []
    for u in ov.get("upcoming") or []:
        due = date.fromisoformat(u["due_date"])
        if (due - today).days > 45:
            continue
        key = f"{u['obligation_id'][:8]}-{u['due_date']}"
        out.append(
            {
                "id": f"rem-{key}",
                "type": "reminder",
                "title": f"Reminder: {u['label']} due {u['due_date']}",
                "description": (
                    f"{u['label']}: {u['amount']} {u['currency']} due on {u['due_date']}."
                ),
                "payload": {
                    "obligation_id": u["obligation_id"],
                    "due_date": u["due_date"],
                    "link": "/app",
                },
            }
        )
        if u["direction"] in ("india_to_abroad", "abroad_to_india"):
            purpose = PURPOSE_BY_CATEGORY.get(u["category"], "other")
            if purpose == "education" and "loan" in (snap.get("funding_sources") or []):
                purpose = "education_loan"
            out.append(
                {
                    "id": f"pay-{key}",
                    "type": "payment_draft",
                    "title": f"Draft simulated payment: {u['label']}",
                    "description": (
                        f"Prepare {u['amount']} {u['currency']} for {u['label']} (simulation only)."
                    ),
                    "payload": {
                        "obligation_id": u["obligation_id"],
                        "amount": u["amount"],
                        "currency": u["currency"],
                        "direction": u["direction"],
                        "purpose": purpose,
                        "due_date": u["due_date"],
                    },
                }
            )
    has_tuition = any(u.get("category") == "tuition" for u in ov.get("upcoming") or [])
    doc_types = {d.get("doc_type") for d in docs}
    if has_tuition and not doc_types & {"tuition_invoice", "offer_letter", "i20", "cas"}:
        out.append(
            {
                "id": "doc-tuition-invoice",
                "type": "document_request",
                "title": "Upload your tuition invoice",
                "description": (
                    "An invoice lets VishwaSetu verify the amount and purpose code before you pay."
                ),
                "payload": {"doc_type": "tuition_invoice", "link": "/app/documents"},
            }
        )
    return out


def _action(deps: Deps):
    async def run(state: VishwaState, ctx: NodeCtx) -> NodeOutcome:
        candidates = _candidates(state.get("results", {}), state["route"], deps.today)
        if not candidates:
            return NodeOutcome(
                update={"proposed_actions": []}, summary="No follow-up actions needed"
            )
        user = json.dumps(
            {
                "question": state["query"],
                "answer": (state.get("answer") or {}).get("text", "")[:1500],
                "candidates": [{k: c[k] for k in ("id", "type", "title")} for c in candidates],
            }
        )
        sel: ActionSelection = await ctx.ask("router", ACTION_SYSTEM, user, ActionSelection)
        by_id = {c["id"]: c for c in candidates}
        chosen = [by_id[i] for i in dict.fromkeys(sel.action_ids) if i in by_id][:3]
        return NodeOutcome(
            update={"proposed_actions": chosen},
            summary=f"{len(chosen)} actions proposed for your approval"
            if chosen
            else "No follow-up actions needed",
            data={"proposed": [c["id"] for c in chosen], "candidates": len(candidates)},
        )

    return run


def _approval(deps: Deps):
    async def node(state: VishwaState) -> dict[str, Any]:
        proposed = state.get("proposed_actions") or []
        if not proposed:
            return {"executed_actions": []}
        decision = interrupt({"actions": proposed})
        approved_ids = set((decision or {}).get("approved_action_ids", []))
        approved = [a for a in proposed if a["id"] in approved_ids]
        _emit(
            "node",
            {
                "node": "action",
                "status": "started",
                "summary": "Executing the actions you approved",
            },
        )
        t0 = time.perf_counter()
        executed = await deps.tools.execute_actions(approved) if approved else []
        latency = int((time.perf_counter() - t0) * 1000)
        summary = (
            f"{len(executed)} of {len(proposed)} actions carried out"
            if approved
            else "No actions approved"
        )
        await deps.tools.audit(
            {
                "node": "action",
                "event": "approval",
                "input": {
                    "proposed": [a["id"] for a in proposed],
                    "approved": sorted(approved_ids),
                },
                "output": {"executed": executed},
                "latency_ms": latency,
            }
        )
        _emit(
            "node",
            {
                "node": "action",
                "status": "completed",
                "summary": summary,
                "data": {"executed": executed},
                "latency_ms": latency,
            },
        )
        return {"executed_actions": executed, "trail": ["approval"]}

    return node


# --------------------------------------------------------------------------- build


def build_graph(deps: Deps, checkpointer: Any):
    g = StateGraph(VishwaState)
    g.add_node("orchestrator", _traced("orchestrator", deps, _orchestrator(deps)))
    g.add_node("profile", _traced("profile", deps, _profile(deps)))
    g.add_node("document", _traced("document", deps, _document(deps)))
    g.add_node("forex", _traced("forex", deps, _forex(deps)))
    g.add_node("compliance", _traced("compliance", deps, _compliance(deps)))
    g.add_node("planning", _traced("planning", deps, _planning(deps)))
    g.add_node("action", _traced("action", deps, _action(deps)))
    g.add_node("approval", _approval(deps))

    g.add_edge(START, "orchestrator")
    g.add_conditional_edges("orchestrator", _fan_out, list(SPECIALISTS))
    for s in SPECIALISTS:
        g.add_edge(s, "planning")
    g.add_edge("planning", "action")
    g.add_edge("action", "approval")
    g.add_edge("approval", END)
    return g.compile(checkpointer=checkpointer)


def initial_state(query: str) -> VishwaState:
    return {
        "query": query,
        "results": {"__reset__": True},
        "answer": None,
        "proposed_actions": [],
        "executed_actions": [],
    }
