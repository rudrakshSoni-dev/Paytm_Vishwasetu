"""Number grounding: every figure in agent prose must trace back to a deterministic tool result.

The LLM is allowed to *quote* numbers, never to produce them. We extract each numeric token
from the narrative and accept it only if it matches a value found anywhere in the tool
results (or in the user's own question), allowing the formatting variants people use:
thousands separators, currency symbols, ±, rounding to 0–2 decimals, and Indian lakh/crore
or k/M compact forms. ISO dates must appear verbatim in the tool results.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

# Small integers are counts/ordinals ("3 obligations", "12 months") and are always allowed.
SMALL_INT_MAX = 12

_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# Tokens mixing digits and letters: identifiers like form "15CA", "A2", "12-month", or a
# number with a unit suffix ("16.41L"). Identifiers are dropped; number+unit is kept.
_TOKEN = re.compile(r"(?<![\w.])[\w.-]*\d[\w.-]*")
_NUM_UNIT = re.compile(
    r"\d{1,3}(?:,\d{2,3})*(?:\.\d+)?(?:lakhs?|crores?|cr|l|k|m|mn|bn)?\.?", re.IGNORECASE
)
_NUMBER = re.compile(
    r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*"
    r"(lakh|lakhs|crore|crores|cr|l|k|m|mn|bn)?(?![\w])",
    re.IGNORECASE,
)
_SCALE = {
    "l": Decimal("1e5"),
    "lakh": Decimal("1e5"),
    "lakhs": Decimal("1e5"),
    "cr": Decimal("1e7"),
    "crore": Decimal("1e7"),
    "crores": Decimal("1e7"),
    "k": Decimal("1e3"),
    "m": Decimal("1e6"),
    "mn": Decimal("1e6"),
    "bn": Decimal("1e9"),
}


@dataclass
class GroundingReport:
    ok: bool
    checked: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)


def _to_decimal(v: Any) -> Decimal | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, Decimal | int | float):
        try:
            return Decimal(str(v))
        except InvalidOperation:
            return None
    if isinstance(v, str):
        s = v.strip().replace(",", "")
        if re.fullmatch(r"[-+]?\d+(\.\d+)?", s):
            return Decimal(s)
    return None


def collect_facts(*sources: Any) -> tuple[set[Decimal], set[str]]:
    """Every number and every ISO date reachable inside the given structures/strings."""
    numbers: set[Decimal] = set()
    dates: set[str] = set()

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list | tuple | set):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            d = _to_decimal(x)
            if d is not None:
                numbers.add(abs(d))
                return
            dates.update(_DATE.findall(x))
            for m in _NUMBER.finditer(_DATE.sub(" ", x)):
                d = _to_decimal(m.group(1))
                if d is not None:
                    numbers.add(abs(d) * _SCALE.get((m.group(2) or "").lower(), Decimal(1)))
        elif hasattr(x, "isoformat"):
            dates.add(x.isoformat()[:10])
        else:
            d = _to_decimal(x)
            if d is not None:
                numbers.add(abs(d))

    for s in sources:
        walk(s)
    return numbers, dates


def _decimals(token: str) -> int:
    return len(token.split(".")[1]) if "." in token else 0


def _round(v: Decimal, places: int) -> Decimal:
    return v.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _matches(value: Decimal, scale: Decimal, places: int, facts: Iterable[Decimal]) -> bool:
    for f in facts:
        scaled = f / scale
        if _round(scaled, places) == value:
            return True
        # Allow truncation as well as rounding (e.g. 16.41L for 16,41,188).
        if (
            places <= 2
            and (scaled - value).copy_abs() < Decimal(1).scaleb(-places)
            and scaled >= value
        ):
            return True
    return False


def _drop_identifier(m: re.Match[str]) -> str:
    token = m.group(0)
    if _NUM_UNIT.fullmatch(token) or not re.search(r"[A-Za-z]", token):
        return token
    return " "


def check_grounding(text: str, *sources: Any) -> GroundingReport:
    numbers, dates = collect_facts(*sources)
    report = GroundingReport(ok=True)

    for d in _DATE.findall(text):
        report.checked.append(d)
        if d not in dates:
            report.unsupported.append(d)
    cleaned = _TOKEN.sub(_drop_identifier, _DATE.sub(" ", text))

    for m in _NUMBER.finditer(cleaned):
        raw, unit = m.group(1), (m.group(2) or "").lower()
        value = Decimal(raw.replace(",", ""))
        report.checked.append(m.group(0).strip())
        if not unit and value == value.to_integral() and value <= SMALL_INT_MAX:
            continue
        scale = _SCALE.get(unit, Decimal(1))
        if not _matches(value, scale, _decimals(raw), numbers):
            report.unsupported.append(m.group(0).strip())

    report.ok = not report.unsupported
    return report
