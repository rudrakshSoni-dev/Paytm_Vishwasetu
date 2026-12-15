"""Multi-agent graph tests: fake LLM, in-memory tools, MemorySaver. No DB, no network."""

import asyncio
import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.agents.contracts import (
    ActionSelection,
    ComplianceAssessment,
    ComplianceFinding,
    PlanNarrative,
    RoutePlan,
)
from app.agents.grounding import check_grounding
from app.agents.llm import LLMResult
from app.agents.runner import run_graph
from app.agents.tools import jsonable
from app.rules.seed_data import RULES

TODAY = date(2026, 12, 15)
OB_ID = str(uuid.uuid4())

OVERVIEW = {
    "as_of": "2026-12-15",
    "base_currency": "GBP",
    "rates": {"GBP": "115.1711", "USD": "88.6288"},
    "cashflow": {
        "base_currency": "GBP",
        "monthly_income": "1334.12",
        "monthly_outflow": "4308.40",
        "monthly_surplus": "-2974.28",
        "savings": "6500.00",
        "runway_months": "2.2",
        "upcoming_90d_total": "19120.55",
        "one_time_next_12m": "0.00",
    },
    "upcoming": [
        {
            "obligation_id": OB_ID,
            "label": "Tuition instalment",
            "category": "tuition",
            "due_date": "2027-01-21",
            "amount": "14250.00",
            "currency": "GBP",
            "amount_inr": "1641188.18",
            "direction": "india_to_abroad",
        },
        {
            "obligation_id": str(uuid.uuid4()),
            "label": "Rent",
            "category": "rent",
            "due_date": "2027-01-01",
            "amount": "1150.00",
            "currency": "GBP",
            "amount_inr": "132447.32",
            "direction": "abroad_local",
        },
    ],
    "exposure": [
        {
            "currency": "GBP",
            "amount_foreign_12m": "47700.00",
            "amount_inr_12m": "5493661.47",
            "rate": "115.1711",
        }
    ],
    "flows": [],
    "lrs": {
        "used_usd": "18000.00",
        "limit_usd": "250000",
        "headroom_usd": "232000.00",
        "rule_id": "IN-LRS-LIMIT",
    },
}


class FakeTools:
    def __init__(self) -> None:
        self.audits: list[dict[str, Any]] = []
        self.executed: list[dict[str, Any]] = []
        self.calls: list[str] = []
        self.in_flight = 0
        self.peak = 0

    async def _slow(self):
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        await asyncio.sleep(0.03)
        self.in_flight -= 1

    async def profile_snapshot(self):
        self.calls.append("profile_snapshot")
        return {
            "segment": "student",
            "residence_country": "GB",
            "base_currency": "GBP",
            "funding_sources": ["loan", "family"],
            "savings_balance": "6500",
            "lrs_used_this_fy_usd": "18000",
            "india_days_this_fy": None,
            "obligations": [{"id": OB_ID}],
            "incomes": [{"label": "Part-time"}],
        }

    async def overview(self):
        self.calls.append("overview")
        await self._slow()
        return OVERVIEW

    async def documents(self):
        self.calls.append("documents")
        await self._slow()
        return []

    async def fx_snapshot(self, currency):
        self.calls.append(f"fx:{currency}")
        await self._slow()
        return {
            "currency": currency,
            "rate": "115.1711",
            "as_of": "2026-12-15",
            "change_30d_pct": "-0.23",
            "bands": {
                "30": {"p5": "110.10", "p50": "115.10", "p95": "120.30"},
                "60": {"p5": "108.00", "p50": "115.00", "p95": "122.80"},
                "90": {"p5": "106.40", "p50": "114.90", "p95": "124.60"},
            },
            "replay_30d": {"worst_pct": "3.10", "best_pct": "-2.80", "median_pct": "0.10"},
            "simulated": True,
        }

    async def remittance_quote(self, currency, amount_foreign, scheme, purpose):
        self.calls.append(f"quote:{scheme}:{purpose}")
        return {
            "currency": currency,
            "amount_foreign": str(amount_foreign),
            "total_inr": "1650000.00",
            "tcs_inr": "0.00",
            "rule_ids": [],
        }

    async def rules(self):
        await self._slow()
        return {r["id"]: jsonable(r) for r in RULES}

    async def execute_actions(self, actions):
        self.executed.extend(actions)
        return [{"id": a["id"], "type": a["type"], "status": "created"} for a in actions]

    async def audit(self, entry):
        self.audits.append(entry)


class FakeLLM:
    """Returns scripted structured outputs by schema; records every call."""

    def __init__(self, script: dict[type, list[Any]]):
        self.script = {k: list(v) for k, v in script.items()}
        self.calls: list[tuple[str, type]] = []

    async def parse(self, *, role, system, user, schema):
        self.calls.append((role, schema))
        queue = self.script[schema]
        value = queue.pop(0) if len(queue) > 1 else queue[0]
        parsed = value(user) if callable(value) else value
        return LLMResult(
            parsed=parsed, model=f"fake-{role}", prompt_hash="0" * 64, tokens_in=10, tokens_out=5
        )


def route(intent="payment_planning", agents=("forex", "compliance"), **kw) -> RoutePlan:
    return RoutePlan(intent=intent, agents=list(agents), rationale="test", **kw)


GOOD_PLAN = PlanNarrative(
    headline="Yes, your January tuition is covered, but your runway is short.",
    body_markdown="Tuition of £14,250 (₹16.41L at the simulated rate) is due on 2027-01-21. "
    "You run a monthly deficit of £2,974, so savings last about 2.2 months.",
    next_steps=["Ask family to send the tuition via your education loan [IN-TCS-LRS]."],
)
BAD_PLAN = PlanNarrative(
    headline="You can comfortably afford it.",
    body_markdown="You will have £9,999 left and the rate will be 121.5 next month.",
    next_steps=[],
)
COMPLIANCE = ComplianceAssessment(
    findings=[
        ComplianceFinding(rule_id="IN-LRS-LIMIT", applies=True, note="Within the annual limit."),
        ComplianceFinding(rule_id="IN-TCS-LRS", applies=True, note="Loan-funded education."),
        ComplianceFinding(rule_id="IN-MADE-UP-RULE", applies=True, note="Invented."),
    ],
    summary="LRS and TCS apply.",
)


def llm_with(plan_outputs, route_plan=None, actions=None) -> FakeLLM:
    return FakeLLM(
        {
            RoutePlan: [route_plan or route()],
            ComplianceAssessment: [COMPLIANCE],
            PlanNarrative: plan_outputs,
            ActionSelection: [actions or ActionSelection(action_ids=[], reason="none")],
        }
    )


async def collect(
    tools, llm, saver, thread="t1", resume=None, query="Can I pay my January tuition?"
):
    events = []
    async for name, data in run_graph(
        query=query,
        run_id=uuid.uuid4(),
        thread_id=thread,
        tools=tools,
        llm=llm,
        checkpointer=saver,
        resume=resume,
        today=TODAY,
    ):
        events.append((name, data))
    return events


# --------------------------------------------------------------------------- routing


async def test_routing_forces_required_specialists_and_emits_route():
    tools = FakeTools()
    llm = llm_with([GOOD_PLAN], route_plan=route(intent="compliance_check", agents=["profile"]))
    events = await collect(tools, llm, MemorySaver())
    r = next(d for n, d in events if n == "route")
    assert r["intent"] == "compliance_check"
    assert r["agents"] == ["profile", "compliance", "planning", "action"]
    nodes = [d["node"] for n, d in events if n == "node" and d["status"] == "completed"]
    assert "document" not in nodes and "forex" not in nodes
    assert nodes[0] == "orchestrator" and nodes[-1] == "action"


async def test_invented_amounts_are_dropped_and_stated_ones_kept():
    tools = FakeTools()
    llm = llm_with([GOOD_PLAN], route_plan=route(currency="GBP", amount_foreign=5000))
    await collect(tools, llm, MemorySaver(), query="What will it cost to send tuition?")
    assert not any(c.startswith("quote:") for c in tools.calls)

    tools2 = FakeTools()
    llm2 = llm_with([GOOD_PLAN], route_plan=route(currency="GBP", amount_foreign=5000))
    await collect(
        tools2, llm2, MemorySaver(), query="What will it cost to send £5,000 for tuition?"
    )
    assert "quote:lrs:education" in tools2.calls


# --------------------------------------------------------------------------- fan-out


async def test_parallel_fan_out_runs_all_specialists_before_planning():
    tools = FakeTools()
    llm = llm_with(
        [GOOD_PLAN], route_plan=route(intent="general", agents=["document", "forex", "compliance"])
    )
    events = await collect(tools, llm, MemorySaver())
    order = [(d["node"], d["status"]) for n, d in events if n == "node"]
    specialists = {"profile", "document", "forex", "compliance"}
    started = [i for i, (node, s) in enumerate(order) if node in specialists and s == "started"]
    completed = [i for i, (node, s) in enumerate(order) if node in specialists and s == "completed"]
    planning_start = order.index(("planning", "started"))
    assert len(started) == 4 and len(completed) == 4
    # The specialists ran concurrently (same superstep) and all finished before planning.
    assert tools.peak >= 3
    assert max(completed) < planning_start
    # Every node is audited.
    assert {a["node"] for a in tools.audits} >= specialists | {"orchestrator", "planning", "action"}


# --------------------------------------------------------------------------- grounding


def test_grounding_accepts_formatting_variants():
    facts = {"a": "1641188.18", "b": "2974.28", "c": "2.2", "d": "2027-01-21", "rate": "115.1711"}
    text = (
        "₹16,41,188 or ₹16.41L (0.16 Cr), deficit £2,974, runway 2.2 months, "
        "due 2027-01-21, rate 115.17, Form 15CA, 12-month view."
    )
    report = check_grounding(text, facts)
    assert report.ok, report.unsupported


def test_grounding_rejects_invented_numbers_and_dates():
    report = check_grounding(
        "Rate will be 121.5 on 2027-02-02 and you keep £9,999.", {"rate": "115.17"}
    )
    assert set(report.unsupported) == {"121.5", "2027-02-02", "9,999"}


async def test_planning_passes_when_grounded():
    tools = FakeTools()
    events = await collect(tools, llm_with([GOOD_PLAN]), MemorySaver())
    answer = next(d for n, d in events if n == "answer")
    assert answer["numbers_verified"] is True
    planning = next(
        d
        for n, d in events
        if n == "node" and d["node"] == "planning" and d["status"] == "completed"
    )
    assert planning["data"]["attempts"] == 1 and planning["data"]["verified_by"] == "llm"


async def test_planning_retries_once_then_succeeds():
    llm = llm_with([BAD_PLAN, GOOD_PLAN])
    events = await collect(FakeTools(), llm, MemorySaver())
    planning = next(
        d
        for n, d in events
        if n == "node" and d["node"] == "planning" and d["status"] == "completed"
    )
    assert planning["data"]["attempts"] == 2 and planning["data"]["verified_by"] == "llm"
    assert sum(1 for _, s in llm.calls if s is PlanNarrative) == 2


async def test_planning_falls_back_to_template_after_two_failures():
    llm = llm_with([BAD_PLAN, BAD_PLAN])
    events = await collect(FakeTools(), llm, MemorySaver())
    answer = next(d for n, d in events if n == "answer")
    assert answer["numbers_verified"] is True
    assert "9,999" not in answer["text"] and "121.5" not in answer["text"]
    planning = next(
        d
        for n, d in events
        if n == "node" and d["node"] == "planning" and d["status"] == "completed"
    )
    assert planning["data"]["verified_by"] == "template"


# --------------------------------------------------------------------------- compliance


async def test_compliance_drops_unknown_rule_ids():
    events = await collect(FakeTools(), llm_with([GOOD_PLAN]), MemorySaver())
    comp = next(
        d
        for n, d in events
        if n == "node" and d["node"] == "compliance" and d["status"] == "completed"
    )
    assert comp["data"]["dropped"] == ["IN-MADE-UP-RULE"]
    answer = next(d for n, d in events if n == "answer")
    cited = {c["rule_id"] for c in answer["citations"]}
    assert cited == {"IN-LRS-LIMIT", "IN-TCS-LRS"}
    assert all(c["source_url"].startswith("https://") for c in answer["citations"])


# --------------------------------------------------------------------------- approval


async def test_interrupt_and_resume_executes_only_approved_actions():
    saver = MemorySaver()
    tools = FakeTools()
    selection = ActionSelection(
        action_ids=[
            f"pay-{OB_ID[:8]}-2027-01-21",
            f"rem-{OB_ID[:8]}-2027-01-21",
            "not-a-candidate",
        ],
        reason="tuition",
    )
    llm = llm_with([GOOD_PLAN], actions=selection)
    events = await collect(tools, llm, saver, thread="approve-1")
    approval = next(d for n, d in events if n == "approval_required")
    ids = [a["id"] for a in approval["actions"]]
    assert ids == [f"pay-{OB_ID[:8]}-2027-01-21", f"rem-{OB_ID[:8]}-2027-01-21"]
    assert approval["actions"][0]["payload"]["purpose"] == "education_loan"
    assert tools.executed == []

    resumed = await collect(
        tools, llm, saver, thread="approve-1", resume={"approved_action_ids": [ids[1]]}
    )
    assert [a["id"] for a in tools.executed] == [ids[1]]
    done = [
        d
        for n, d in resumed
        if n == "node" and d["node"] == "action" and d["status"] == "completed"
    ]
    assert done and done[0]["data"]["executed"][0]["status"] == "created"
    # The orchestrator and specialists do not re-run on resume.
    assert not any(n == "route" for n, _ in resumed)


async def test_no_actions_means_no_interrupt():
    events = await collect(FakeTools(), llm_with([GOOD_PLAN]), MemorySaver())
    assert not any(n == "approval_required" for n, _ in events)


def test_jsonable_handles_decimals_and_dates():
    assert jsonable({"a": Decimal("1.50"), "d": TODAY}) == {"a": "1.50", "d": "2026-12-15"}


async def _stalled_graph(answer: bool):
    yield "route", {"intent": "general", "agents": []}
    if answer:
        yield "answer", {"text": "ok"}
    await asyncio.sleep(3600)
    yield "done", {}


@pytest.mark.parametrize(
    ("answered", "expected"),
    [(True, {"status": "completed"}), (False, {"status": "failed"})],
)
async def test_disconnect_mid_stream_records_final_status(monkeypatch, answered, expected):
    from app.agents import runner

    writes: list[dict] = []

    async def fake_finish(run_id, **fields):
        writes.append(fields)

    monkeypatch.setattr(runner, "_finish_run", fake_finish)
    events = runner._drive(uuid.uuid4(), _stalled_graph(answered))

    async def consume():
        async for _ in events:
            pass

    task = asyncio.create_task(consume())
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    final = writes[-1]
    assert final["status"] == expected["status"]
    assert ("error" in final) == (not answered)
