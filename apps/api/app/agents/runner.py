"""Runs the graph for one user and turns it into the SSE event contract the UI consumes."""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from datetime import UTC, date, datetime
from typing import Any

from langgraph.types import Command

from app.agents.graph import Deps, build_graph, initial_state
from app.agents.llm import LLM, LLMUnavailableError, default_llm
from app.agents.tools import AgentTools, DbAgentTools, jsonable
from app.core.logging import log

Event = tuple[str, dict[str, Any]]

_checkpointer: Any = None
_lock = asyncio.Lock()


async def get_checkpointer() -> Any:
    """Postgres checkpointer (durable interrupts across restarts); in-memory if unavailable."""
    global _checkpointer
    if _checkpointer is not None:
        return _checkpointer
    async with _lock:
        if _checkpointer is not None:
            return _checkpointer
        try:
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
            from psycopg.rows import dict_row
            from psycopg_pool import AsyncConnectionPool

            from app.core.config import get_settings

            pool = AsyncConnectionPool(
                get_settings().database_url,
                max_size=5,
                open=False,
                kwargs={"autocommit": True, "prepare_threshold": None, "row_factory": dict_row},
            )
            await pool.open()
            saver = AsyncPostgresSaver(pool)  # type: ignore[arg-type]
            await saver.setup()
            _checkpointer = saver
        except Exception as exc:  # pragma: no cover - depends on infrastructure
            from langgraph.checkpoint.memory import MemorySaver

            log.warning("agents.checkpointer.fallback", error=str(exc))
            _checkpointer = MemorySaver()
    return _checkpointer


async def _stream(graph: Any, payload: Any, config: dict[str, Any]) -> AsyncIterator[Event]:
    """Forward custom node events; translate interrupts into approval requests."""
    async for mode, chunk in graph.astream(payload, config, stream_mode=["custom", "updates"]):
        if mode == "custom":
            yield chunk["event"], chunk["data"]
        elif mode == "updates" and "__interrupt__" in chunk:
            for intr in chunk["__interrupt__"]:
                yield "approval_required", jsonable(intr.value)


async def run_graph(
    *,
    query: str,
    run_id: uuid.UUID,
    thread_id: str,
    tools: AgentTools,
    llm: LLM,
    checkpointer: Any,
    resume: dict[str, Any] | None = None,
    today: date | None = None,
) -> AsyncIterator[Event]:
    deps = Deps(tools=tools, llm=llm, today=today) if today else Deps(tools=tools, llm=llm)
    graph = build_graph(deps, checkpointer)
    config = {"configurable": {"thread_id": thread_id}}
    payload: Any = Command(resume=resume) if resume is not None else initial_state(query)
    async for ev in _stream(graph, payload, config):
        yield ev


# --------------------------------------------------------------------------- persistence


async def _create_run(
    user_id: uuid.UUID, query: str, thread_id: str | None
) -> tuple[uuid.UUID, str]:
    from app.core.db import SessionLocal
    from app.models import AgentRun

    async with SessionLocal() as db:
        run = AgentRun(user_id=user_id, query=query, status="running")
        db.add(run)
        await db.flush()
        tid = thread_id or f"run-{run.id}"
        run.route = {"thread_id": tid}
        await db.commit()
        return run.id, tid


async def _finish_run(run_id: uuid.UUID, **fields: Any) -> None:
    from app.core.db import SessionLocal
    from app.models import AgentRun

    async with SessionLocal() as db:
        run = await db.get(AgentRun, run_id)
        if run is None:
            return
        if "route" in fields:
            fields["route"] = {**(run.route or {}), **fields["route"]}
        for k, v in fields.items():
            setattr(run, k, v)
        if fields.get("status") in ("completed", "failed"):
            run.finished_at = datetime.now(UTC)
        await db.commit()


async def stream_new_run(
    user_id: uuid.UUID, query: str, thread_id: str | None
) -> AsyncIterator[Event]:
    try:
        llm = default_llm()
    except LLMUnavailableError as exc:
        yield "error", {"message": str(exc)}
        yield "done", {"run_id": None, "status": "failed"}
        return

    run_id, tid = await _create_run(user_id, query, thread_id)
    yield "run", {"run_id": str(run_id), "thread_id": tid}
    graph_events = run_graph(
        query=query,
        run_id=run_id,
        thread_id=tid,
        tools=DbAgentTools(user_id, run_id),
        llm=llm,
        checkpointer=await get_checkpointer(),
    )
    async with contextlib.aclosing(_drive(run_id, graph_events)) as events:
        async for ev in events:
            yield ev


async def stream_resume(
    user_id: uuid.UUID, run_id: uuid.UUID, thread_id: str, query: str, approved: list[str]
) -> AsyncIterator[Event]:
    try:
        llm = default_llm()
    except LLMUnavailableError as exc:
        yield "error", {"message": str(exc)}
        yield "done", {"run_id": str(run_id), "status": "failed"}
        return
    await _finish_run(run_id, status="running")
    graph_events = run_graph(
        query=query,
        run_id=run_id,
        thread_id=thread_id,
        tools=DbAgentTools(user_id, run_id),
        llm=llm,
        checkpointer=await get_checkpointer(),
        resume={"approved_action_ids": approved},
    )
    async with contextlib.aclosing(_drive(run_id, graph_events)) as events:
        async for ev in events:
            yield ev


async def _drive(run_id: uuid.UUID, events: AsyncIterator[Event]) -> AsyncGenerator[Event, None]:
    """Persist route/answer/status as events flow past, and always end with `done`."""
    status = "completed"
    answered = False
    try:
        async for name, data in events:
            if name == "route":
                await _finish_run(run_id, intent=data["intent"], route={"plan": data})
            elif name == "answer":
                answered = True
                await _finish_run(run_id, result=data)
            elif name == "approval_required":
                status = "awaiting_approval"
            yield name, data
    except (asyncio.CancelledError, GeneratorExit):
        # The client went away mid-stream: record how far the run got instead of leaving it
        # "running" forever. Shielded so the write survives the cancellation that brought us here.
        if status == "awaiting_approval" or answered:
            fields: dict[str, Any] = {"status": status}
        else:
            fields = {"status": "failed", "error": "Stream closed before the run finished"}
        await asyncio.shield(_finish_run(run_id, **fields))
        raise
    except Exception as exc:
        log.error("agents.run.failed", run_id=str(run_id), error=str(exc))
        status = "failed"
        await _finish_run(run_id, status="failed", error=str(exc)[:2000])
        yield "error", {"message": f"The agents could not finish: {exc}"}
        yield "done", {"run_id": str(run_id), "status": "failed"}
        return
    await _finish_run(run_id, status=status)
    yield "done", {"run_id": str(run_id), "status": status}
