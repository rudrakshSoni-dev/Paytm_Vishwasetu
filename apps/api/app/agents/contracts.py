"""Structured outputs the LLM must return. None of them carry monetary values the model invents."""

from typing import Literal

from pydantic import BaseModel, Field

AgentName = Literal["profile", "document", "forex", "compliance"]
Intent = Literal[
    "cashflow_plan",
    "payment_planning",
    "fx_timing",
    "compliance_check",
    "document_review",
    "general",
]
Currency = Literal["USD", "GBP", "CAD", "AUD", "AED", "EUR"]
RemitPurpose = Literal[
    "education_loan",
    "education",
    "medical",
    "family_maintenance",
    "gift",
    "investment",
    "other",
]


class RoutePlan(BaseModel):
    intent: Intent
    agents: list[AgentName] = Field(description="Specialists needed for this question.")
    rationale: str = Field(description="One sentence on why these agents were chosen.")
    currency: Currency | None = Field(
        default=None, description="Foreign currency the question is about, if any."
    )
    amount_foreign: float | None = Field(
        default=None,
        description="Amount in that currency ONLY if the user stated it explicitly; else null.",
    )
    purpose: RemitPurpose | None = Field(
        default=None, description="Remittance purpose if the question implies one."
    )


class ComplianceFinding(BaseModel):
    rule_id: str = Field(description="Must be an id from the provided rule register.")
    applies: bool
    note: str = Field(description="One or two sentences; quote parameters only from the rule.")


class ComplianceAssessment(BaseModel):
    findings: list[ComplianceFinding]
    summary: str


class PlanNarrative(BaseModel):
    headline: str = Field(description="One-sentence direct answer to the user's question.")
    body_markdown: str = Field(
        description="2-5 short paragraphs or bullets. Use only numbers present in the facts."
    )
    next_steps: list[str] = Field(description="Up to 3 concrete next steps.")


class ActionSelection(BaseModel):
    action_ids: list[str] = Field(description="Ids chosen from the candidate list, at most 3.")
    reason: str
