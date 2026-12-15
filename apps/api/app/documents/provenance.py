"""Provenance: every extracted value must point at text that is really in the document."""

from __future__ import annotations

import re
from typing import Any

from app.documents.ocr import OcrResult, OcrWord

_WS = re.compile(r"\s+")
_TOKEN_STRIP = re.compile(r"^[^\w£$€₹]+|[^\w%]+$")


def norm(s: str) -> str:
    return _WS.sub(" ", s).strip().lower()


def _tok(s: str) -> str:
    return _TOKEN_STRIP.sub("", s.lower())


def _digits(s: str) -> str:
    d = re.sub(r"[^\d.]", "", s)
    d = re.sub(r"\.0+$", "", d).replace(",", "")
    return d.replace(".", "")


def find_page(snippet: str, ocr: OcrResult, hint: int | None = None) -> int | None:
    target = norm(snippet)
    if not target:
        return None
    ordered = sorted(ocr.pages, key=lambda p: 0 if p.number == hint else 1)
    for page in ordered:
        if target in norm(page.text):
            return page.number
    return None


def locate_bbox(snippet: str, ocr: OcrResult, page: int) -> list[float] | None:
    """Union of word boxes for the snippet's token sequence on the page: [x0, y0, x1, y1]."""
    words: list[OcrWord] = next((p.words for p in ocr.pages if p.number == page), [])
    tokens = [t for t in (_tok(x) for x in snippet.split()) if t]
    if not tokens or not words:
        return None
    wtoks = [_tok(w.text) for w in words]
    n = len(tokens)
    for i in range(len(words) - n + 1):
        if wtoks[i : i + n] == tokens:
            span = words[i : i + n]
            return [
                round(min(w.x0 for w in span), 4),
                round(min(w.y0 for w in span), 4),
                round(max(w.x1 for w in span), 4),
                round(max(w.y1 for w in span), 4),
            ]
    # Fall back to anchoring on the first and last tokens (OCR may split or merge words).
    for i, t in enumerate(wtoks):
        if t == tokens[0]:
            for j in range(i, min(i + n + 6, len(words))):
                if wtoks[j] == tokens[-1]:
                    span = words[i : j + 1]
                    return [
                        round(min(w.x0 for w in span), 4),
                        round(min(w.y0 for w in span), 4),
                        round(max(w.x1 for w in span), 4),
                        round(max(w.y1 for w in span), 4),
                    ]
    return None


def value_supported(value: str, snippet: str) -> bool:
    """Numeric values must appear in their snippet; text values must overlap with it."""
    if re.search(r"\d", value):
        vd = _digits(value)
        return bool(vd) and vd in _digits(snippet)
    v = norm(value)
    s = norm(snippet)
    if v in s:
        return True
    vt = {t for t in (_tok(x) for x in v.split()) if len(t) > 2}
    st = {t for t in (_tok(x) for x in s.split()) if t}
    return bool(vt) and len(vt & st) / len(vt) >= 0.5


def verify_fields(
    fields: list[dict[str, Any]], ocr: OcrResult
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split fields into (verified, rejected). Verified fields get the real page and a bbox."""
    kept: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for f in fields:
        value = f.get("value")
        snippet = (f.get("snippet") or "").strip()
        if value in (None, "") or not snippet:
            continue
        page = find_page(snippet, ocr, f.get("page"))
        if page is None or not value_supported(str(value), snippet):
            rejected.append({**f, "reason": "snippet not found in document text"})
            continue
        kept.append(
            {
                **f,
                "value": str(value).strip(),
                "page": page,
                "confidence": round(max(0.0, min(1.0, float(f.get("confidence") or 0))), 2),
                "bbox": locate_bbox(snippet, ocr, page),
            }
        )
    return kept, rejected
