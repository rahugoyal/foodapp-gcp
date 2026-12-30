"""LLMOps Pillar 1 — PII & Secret Redaction for Logs & Traces.

Design Doc §9 & §19:
  100% of production logs and LLM traces must scrub emails, phone numbers,
  card numbers, bearer JWTs, and API keys before leaving the process.
"""

from __future__ import annotations

import re
from typing import Any

# Ordered from most specific (tokens/cards) to broadest (phones/emails)
_REDACTION_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"Bearer\s+[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+"), "Bearer [REDACTED_JWT]"),
    (re.compile(r"\b(gsk_|ghp_|github_pat_|AIza|sk-)[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[REDACTED_CARD]"),
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"(?i)\b(otp|cvv|cvc|pin)(\s*(?:is|:|=|-))?\s*\d{3,6}\b"), r"\1 [REDACTED_SECRET]"),
    (re.compile(r"(?:\+91[\-\s]?)?\b[6-9]\d{9}\b"), "[REDACTED_PHONE]"),
]

_SENSITIVE_KEYS = {"password", "authorization", "token", "access_token", "api_key", "cvv", "card_number", "fcm_token"}


def redact_text(text: str) -> str:
    """Scrub known PII and secret patterns from any log string."""
    cleaned = text
    for pattern, replacement in _REDACTION_RULES:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def redact_value(value: Any, key: str = "") -> Any:
    """Recursively redact dicts, lists, and strings while leaving numbers/bools intact."""
    if key.lower() in _SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {k: redact_value(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_value(v) for v in value]
    return value
