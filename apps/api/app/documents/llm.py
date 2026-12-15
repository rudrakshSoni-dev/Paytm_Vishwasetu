"""LLM access for document intelligence. Swappable so tests run with a fake, offline."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel

from app.core.config import get_settings
from app.core.gemini import generate, http_options, model_chain
from app.documents.specs import (
    DOC_TYPES,
    Classification,
    VisionTranscript,
    extraction_schema,
)

MAX_TEXT_CHARS = 30_000

CLASSIFY_PROMPT = (
    "You classify financial documents for Indian students and NRIs. Choose exactly one doc_type "
    f"from: {', '.join(DOC_TYPES)}. Use 'other' when unsure."
)
EXTRACT_PROMPT = (
    "Extract the requested fields from the document text. Rules: copy values exactly as written; "
    "never infer, compute or convert values; if a field is not present return value null and an "
    "empty snippet; every snippet must be an exact verbatim substring of the document text "
    "(same characters, may span one line) that contains the value; page is the '=== Page N ===' "
    "section the snippet appears in."
)
VISION_PROMPT = (
    "Transcribe all text on each page image verbatim, line by line, preserving numbers, currency "
    "symbols and dates exactly. Do not summarise or correct anything."
)


class DocumentLLM(Protocol):
    model: str

    def classify(self, text: str) -> Classification: ...

    def extract(self, doc_type: str, text: str) -> BaseModel: ...

    def transcribe(self, images: list[bytes]) -> VisionTranscript: ...


class GeminiDocumentLLM:
    def __init__(self) -> None:
        from google import genai

        s = get_settings()
        self._client = genai.Client(api_key=s.gemini_api_key, http_options=http_options(90))
        self.model = s.gemini_model_reasoning
        self._router_model = s.gemini_model_router
        self._vision_model = s.gemini_model_vision
        self._fallback = s.gemini_model_fallback
        self._s = s

    def _parse(
        self, model: str, thinking: str, instructions: str, contents: Any, fmt: type[BaseModel]
    ) -> Any:
        used, resp = generate(
            self._client,
            model_chain(model, self._fallback),
            system=instructions,
            contents=contents,
            schema=fmt,
            thinking=thinking,
        )
        if not resp.text:
            raise RuntimeError("The model returned no structured output")
        self.model = used
        return fmt.model_validate_json(resp.text)

    def classify(self, text: str) -> Classification:
        return self._parse(  # type: ignore[no-any-return]
            self._router_model,
            self._s.gemini_thinking_router,
            CLASSIFY_PROMPT,
            text[:8000],
            Classification,
        )

    def extract(self, doc_type: str, text: str) -> BaseModel:
        # Verbatim field copying gains nothing from deliberation, so it runs at the vision level.
        return self._parse(  # type: ignore[no-any-return]
            self._s.gemini_model_reasoning,
            self._s.gemini_thinking_vision,
            EXTRACT_PROMPT,
            text[:MAX_TEXT_CHARS],
            extraction_schema(doc_type),
        )

    def transcribe(self, images: list[bytes]) -> VisionTranscript:
        from google.genai import types

        parts: list[Any] = ["Pages in order:"]
        parts += [types.Part.from_bytes(data=img, mime_type="image/png") for img in images[:6]]
        return self._parse(  # type: ignore[no-any-return]
            self._vision_model,
            self._s.gemini_thinking_vision,
            VISION_PROMPT,
            parts,
            VisionTranscript,
        )


def default_llm() -> DocumentLLM | None:
    """The Gemini client when a key is configured; None means run deterministic paths only."""
    return GeminiDocumentLLM() if get_settings().gemini_api_key else None
