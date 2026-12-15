"""Shared Gemini plumbing: request config, retries, thinking levels and overload fallback.

Every call asks for JSON matching a Pydantic model's schema; callers validate the text with
that model, so nothing unvalidated reaches the agents or the document pipeline.
"""

from __future__ import annotations

from typing import Any

import httpx
from google.genai import errors, types
from pydantic import BaseModel

# Rate limits and transient overloads: retried by the SDK, then failed over to the fallback model.
TRANSIENT_CODES = [429, 500, 503, 504]


def http_options(timeout_s: int = 40) -> types.HttpOptions:
    return types.HttpOptions(
        timeout=timeout_s * 1000,
        retry_options=types.HttpRetryOptions(
            attempts=2, initial_delay=1.0, max_delay=4.0, http_status_codes=TRANSIENT_CODES
        ),
    )


def generate_config(
    system: str, schema: type[BaseModel], thinking: str | None
) -> types.GenerateContentConfig:
    return types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json",
        response_json_schema=schema.model_json_schema(),
        thinking_config=types.ThinkingConfig(thinking_level=thinking.upper()) if thinking else None,  # type: ignore[arg-type]
    )


def model_chain(primary: str, fallback: str) -> list[str]:
    return [primary] if not fallback or fallback == primary else [primary, fallback]


def is_transient(exc: Exception) -> bool:
    if isinstance(exc, httpx.TimeoutException):
        return True
    return isinstance(exc, errors.APIError) and exc.code in TRANSIENT_CODES


def is_unsupported_thinking(exc: Exception) -> bool:
    """Thinking levels differ per model (e.g. some reject MINIMAL); retry without one."""
    return (
        isinstance(exc, errors.ClientError)
        and exc.code == 400
        and "thinking" in str(exc.message or "").lower()
    )


def generate(
    client: Any,
    models: list[str],
    *,
    system: str,
    contents: Any,
    schema: type[BaseModel],
    thinking: str | None,
) -> tuple[str, Any]:
    """Blocking call. Returns (model actually used, response)."""
    for i, model in enumerate(models):
        level = thinking
        while True:
            try:
                cfg = generate_config(system, schema, level)
                return model, client.models.generate_content(
                    model=model, contents=contents, config=cfg
                )
            except Exception as exc:
                if level and is_unsupported_thinking(exc):
                    level = None
                    continue
                if is_transient(exc) and i < len(models) - 1:
                    break
                raise
    raise RuntimeError("no Gemini model configured")


async def agenerate(
    client: Any,
    models: list[str],
    *,
    system: str,
    contents: Any,
    schema: type[BaseModel],
    thinking: str | None,
) -> tuple[str, Any]:
    """Async twin of `generate`."""
    for i, model in enumerate(models):
        level = thinking
        while True:
            try:
                cfg = generate_config(system, schema, level)
                return model, await client.aio.models.generate_content(
                    model=model, contents=contents, config=cfg
                )
            except Exception as exc:
                if level and is_unsupported_thinking(exc):
                    level = None
                    continue
                if is_transient(exc) and i < len(models) - 1:
                    break
                raise
    raise RuntimeError("no Gemini model configured")
