from datetime import date
from typing import Any

from pydantic import BaseModel


class RuleOut(BaseModel):
    id: str
    jurisdiction: str
    category: str
    title: str
    summary: str
    parameters: dict[str, Any]
    source_name: str
    source_url: str
    effective_from: date | None
    verify_with_ad_bank: bool
    last_reviewed: date | None


class RulesResponse(BaseModel):
    rules: list[RuleOut]
    disclaimer: str = (
        "Reference summaries for planning only — not legal or tax advice. Confirm with your "
        "Authorised Dealer bank or a qualified adviser before acting."
    )
