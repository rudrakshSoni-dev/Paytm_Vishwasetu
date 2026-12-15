"""Simulated payment-intent state machine. Pure functions — no I/O."""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import StrEnum

PARTNER = "Simulated partner bank (sandbox)"
DISCLAIMER = (
    "Simulation only. VishwaSetu prepares and simulates payments; no money moves. A real transfer "
    "would be executed only by an authorised dealer bank or regulated partner, with your consent."
)

# Lazy progression after submission (seconds since the simulated submission).
PROCESSING_AFTER = timedelta(seconds=20)
SETTLED_AFTER = timedelta(seconds=60)


class PaymentStatus(StrEnum):
    DRAFT = "draft"
    QUOTED = "quoted"
    COMPLIANCE_CHECKED = "compliance_checked"
    CONSENTED = "consented"
    SIMULATED_SUBMITTED = "simulated_submitted"
    SIMULATED_PROCESSING = "simulated_processing"
    SIMULATED_SETTLED = "simulated_settled"
    CANCELLED = "cancelled"


S = PaymentStatus
TRANSITIONS: dict[PaymentStatus, frozenset[PaymentStatus]] = {
    S.DRAFT: frozenset({S.QUOTED, S.CANCELLED}),
    S.QUOTED: frozenset({S.COMPLIANCE_CHECKED, S.CANCELLED}),
    S.COMPLIANCE_CHECKED: frozenset({S.CONSENTED, S.CANCELLED}),
    S.CONSENTED: frozenset({S.SIMULATED_SUBMITTED, S.CANCELLED}),
    S.SIMULATED_SUBMITTED: frozenset({S.SIMULATED_PROCESSING}),
    S.SIMULATED_PROCESSING: frozenset({S.SIMULATED_SETTLED}),
    S.SIMULATED_SETTLED: frozenset(),
    S.CANCELLED: frozenset(),
}

EVENT_NOTES: dict[PaymentStatus, str] = {
    S.DRAFT: "Draft created.",
    S.QUOTED: "Quote computed from simulated rates and cited rules.",
    S.COMPLIANCE_CHECKED: "Compliance checklist evaluated.",
    S.CONSENTED: "You reviewed the quote and consented to the simulation.",
    S.SIMULATED_SUBMITTED: f"Handed to {PARTNER}. No real money moves.",
    S.SIMULATED_PROCESSING: "Simulated partner is processing (sandbox).",
    S.SIMULATED_SETTLED: "Simulated settlement complete. No real transfer took place.",
    S.CANCELLED: "Cancelled by you.",
}


class InvalidTransitionError(ValueError):
    pass


def can_transition(current: PaymentStatus | str, target: PaymentStatus | str) -> bool:
    return PaymentStatus(target) in TRANSITIONS[PaymentStatus(current)]


def assert_transition(current: PaymentStatus | str, target: PaymentStatus | str) -> PaymentStatus:
    if not can_transition(current, target):
        raise InvalidTransitionError(f"Cannot move a payment from {current} to {target}")
    return PaymentStatus(target)


def progression(
    status: PaymentStatus | str, submitted_at: datetime, now: datetime
) -> list[tuple[PaymentStatus, datetime]]:
    """Statuses the simulated partner has passed since submission, with the time each was reached.

    Deterministic: processing at submitted_at + 20 s, settled at + 60 s. Only steps beyond the
    current status are returned, so callers can append them as events.
    """
    status = PaymentStatus(status)
    schedule = [
        (S.SIMULATED_PROCESSING, submitted_at + PROCESSING_AFTER),
        (S.SIMULATED_SETTLED, submitted_at + SETTLED_AFTER),
    ]
    order = [S.SIMULATED_SUBMITTED, S.SIMULATED_PROCESSING, S.SIMULATED_SETTLED]
    if status not in order:
        return []
    reached = order.index(status)
    return [(s, at) for s, at in schedule if order.index(s) > reached and now >= at]
