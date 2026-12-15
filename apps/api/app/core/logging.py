import logging
import re
from typing import Any

import structlog

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_LONG_DIGITS = re.compile(r"\b\d{9,18}\b")  # account numbers, phone numbers
_PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_SENSITIVE_KEYS = {"authorization", "password", "token", "access_token", "api_key"}


def redact(value: Any) -> Any:
    """Strip PII from structures before they reach logs or the agent audit trail."""
    if isinstance(value, str):
        value = _EMAIL.sub("[email]", value)
        value = _PAN.sub("[pan]", value)
        return _LONG_DIGITS.sub("[number]", value)
    if isinstance(value, dict):
        return {
            k: "[redacted]" if k.lower() in _SENSITIVE_KEYS else redact(v) for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [redact(v) for v in value]
    return value


def _redact_processor(_: Any, __: str, event_dict: dict) -> dict:
    return redact(event_dict)  # type: ignore[no-any-return]


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            _redact_processor,
            structlog.processors.JSONRenderer(),
        ]
    )


log = structlog.get_logger()
