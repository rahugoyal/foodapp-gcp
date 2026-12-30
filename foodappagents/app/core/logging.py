import contextvars
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from app.observability.redaction import redact_text, redact_value

# Async-safe per-request context (isolated per concurrent request)
trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")
user_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("user_id", default="-")


def set_request_context(trace_id: str, user_id: str = "-") -> None:
    """Attach trace_id and user_id to the current async request context."""
    trace_id_var.set(trace_id)
    user_id_var.set(user_id)


def get_trace_id() -> str:
    """Read the current request's trace_id (useful for forwarding X-Request-ID)."""
    return trace_id_var.get()


class JsonFormatter(logging.Formatter):
    """Formats every log record as a single PII-redacted JSON line (Cloud Logging native)."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            # Cloud Logging natively parses "severity" for filtering & alerting
            "severity": record.levelname,
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
            "trace_id": trace_id_var.get(),
            "user_id": user_id_var.get(),
        }

        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload.update(redact_value(extra_data))

        if record.exc_info:
            payload["exception"] = redact_text(self.formatException(record.exc_info))

        return json.dumps(payload)


def setup_logging(level: str = "INFO") -> None:
    """Configure root logger once at application startup."""
    root = logging.getLogger()
    root.setLevel(level.upper())

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    # Replace existing handlers so we don't print duplicate log lines
    root.handlers.clear()
    root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger (usage: logger = get_logger(__name__))."""
    return logging.getLogger(name)