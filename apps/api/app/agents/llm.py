"""Structured-output LLM access. Agents only ever receive validated Pydantic objects."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMUnavailableError(RuntimeError):
    """Raised when no Gemini key is configured."""


@dataclass(frozen=True)
class LLMResult[T: BaseModel]:
    parsed: T
    model: str
    prompt_hash: str
    tokens_in: int | None = None
    tokens_out: int | None = None


def prompt_hash(system: str, user: str) -> str:
    return hashlib.sha256(f"{system}\n---\n{user}".encode()).hexdigest()


class LLM(Protocol):
    async def parse(self, *, role: str, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        """`role` selects the model tier: router | reasoning | vision."""
        ...


class GeminiLLM:
    """Gemini with JSON-schema structured outputs, validated by Pydantic."""

    def __init__(
        self,
        api_key: str,
        models: dict[str, str],
        *,
        fallback: str = "",
        thinking: dict[str, str] | None = None,
    ):
        if not api_key:
            raise LLMUnavailableError(
                "Gemini API key is not configured (set GEMINI_API_KEY on the API service)."
            )
        from google import genai

        from app.core.gemini import http_options

        self._client = genai.Client(api_key=api_key, http_options=http_options())
        self._models = models
        self._fallback = fallback
        self._thinking = thinking or {}

    async def parse(self, *, role: str, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        from app.core.gemini import agenerate, model_chain

        primary = self._models.get(role) or self._models["reasoning"]
        model, response = await agenerate(
            self._client,
            model_chain(primary, self._fallback),
            system=system,
            contents=user,
            schema=schema,
            thinking=self._thinking.get(role),
        )
        if not response.text:
            raise ValueError(f"{schema.__name__}: model returned no structured output")
        parsed = schema.model_validate_json(response.text)
        usage = getattr(response, "usage_metadata", None)
        return LLMResult(
            parsed=parsed,
            model=model,
            prompt_hash=prompt_hash(system, user),
            tokens_in=getattr(usage, "prompt_token_count", None),
            tokens_out=getattr(usage, "candidates_token_count", None),
        )


def default_llm() -> GeminiLLM:
    from app.core.config import get_settings

    s = get_settings()
    return GeminiLLM(
        s.gemini_api_key,
        {
            "router": s.gemini_model_router,
            "reasoning": s.gemini_model_reasoning,
            "vision": s.gemini_model_vision,
        },
        fallback=s.gemini_model_fallback,
        thinking={
            "router": s.gemini_thinking_router,
            "reasoning": s.gemini_thinking_reasoning,
            "vision": s.gemini_thinking_vision,
        },
    )
