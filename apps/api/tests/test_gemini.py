"""Gemini plumbing: overload fallback and unsupported-thinking retry, with a fake client."""

from types import SimpleNamespace

import httpx
import pytest
from google.genai import errors
from pydantic import BaseModel

from app.core.gemini import agenerate, generate, model_chain


class Out(BaseModel):
    ok: bool


def _err(cls: type[errors.APIError], code: int, message: str) -> errors.APIError:
    return cls(code, {"error": {"code": code, "message": message, "status": "X"}})


class FakeModels:
    def __init__(self, failures: dict[str, list[Exception]]):
        self.failures = failures
        self.calls: list[tuple[str, str | None]] = []

    def generate_content(self, *, model, contents, config):
        level = config.thinking_config.thinking_level if config.thinking_config else None
        self.calls.append((model, level))
        queue = self.failures.get(model, [])
        if queue:
            raise queue.pop(0)
        return SimpleNamespace(text='{"ok": true}')


class FakeAsyncModels(FakeModels):
    async def generate_content(self, **kw):  # type: ignore[override]
        return FakeModels.generate_content(self, **kw)


def test_model_chain_dedupes_fallback():
    assert model_chain("a", "a") == ["a"]
    assert model_chain("a", "") == ["a"]
    assert model_chain("a", "b") == ["a", "b"]


def test_overloaded_primary_fails_over_to_fallback():
    models = FakeModels({"primary": [_err(errors.ServerError, 503, "high demand")]})
    used, resp = generate(
        SimpleNamespace(models=models),
        ["primary", "fallback"],
        system="s",
        contents="c",
        schema=Out,
        thinking="low",
    )
    assert used == "fallback"
    assert Out.model_validate_json(resp.text).ok
    assert [m for m, _ in models.calls] == ["primary", "fallback"]


def test_unsupported_thinking_level_retries_without_it():
    models = FakeModels(
        {"m": [_err(errors.ClientError, 400, "Thinking level MINIMAL is not supported")]}
    )
    used, _ = generate(
        SimpleNamespace(models=models),
        ["m"],
        system="s",
        contents="c",
        schema=Out,
        thinking="minimal",
    )
    assert used == "m"
    assert models.calls[0][1] is not None and models.calls[1] == ("m", None)


def test_non_transient_errors_are_not_swallowed():
    models = FakeModels({"m": [_err(errors.ClientError, 403, "permission denied")]})
    with pytest.raises(errors.ClientError):
        generate(
            SimpleNamespace(models=models),
            ["m", "fb"],
            system="s",
            contents="c",
            schema=Out,
            thinking=None,
        )
    assert [m for m, _ in models.calls] == ["m"]


async def test_async_overload_on_last_model_raises():
    models = FakeAsyncModels(
        {
            "a": [_err(errors.ServerError, 503, "busy")],
            "b": [_err(errors.ServerError, 503, "busy")],
        }
    )
    with pytest.raises(errors.ServerError):
        await agenerate(
            SimpleNamespace(aio=SimpleNamespace(models=models)),
            ["a", "b"],
            system="s",
            contents="c",
            schema=Out,
            thinking=None,
        )
    assert [m for m, _ in models.calls] == ["a", "b"]


def test_timeout_fails_over():
    models = FakeModels({"slow": [httpx.ReadTimeout("timed out")]})
    used, _ = generate(
        SimpleNamespace(models=models),
        ["slow", "fb"],
        system="s",
        contents="c",
        schema=Out,
        thinking=None,
    )
    assert used == "fb"
