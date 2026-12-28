import contextvars
from typing import Any

import httpx

from app.core.auth import AuthUser
from app.core.config import get_settings
from app.core.logging import get_logger, get_trace_id

logger = get_logger(__name__)

# Async-safe holder for the verified caller (never exposed to the LLM!)
_current_user_var: contextvars.ContextVar[AuthUser | None] = contextvars.ContextVar(
    "tool_current_user", default=None
)


def set_tool_user(user: AuthUser) -> None:
    _current_user_var.set(user)


def get_tool_user() -> AuthUser:
    user = _current_user_var.get()
    if user is None:
        raise RuntimeError("Tool called without authenticated user context")
    return user


async def backend_request(
    method: str,
    path: str,
    json_body: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Send an authenticated request to nginx-gateway with trace propagation."""
    settings = get_settings()
    user = get_tool_user()
    headers = {
        "Authorization": f"Bearer {user.token}",
        "X-Request-ID": get_trace_id(),
    }
    if idempotency_key:
        headers["X-Idempotency-Key"] = idempotency_key
    url = f"{settings.backend_gateway_url}{path}"

    try:
        async with httpx.AsyncClient(timeout=settings.backend_timeout_seconds) as client:
            resp = await client.request(method, url, headers=headers, json=json_body)
    except httpx.TimeoutException:
        logger.warning(
            "backend_tool_timeout",
            extra={"extra_data": {"method": method, "path": path}},
        )
        return {
            "error": True,
            "status_code": 504,
            "detail": f"Backend service timed out calling {path}.",
        }
    except httpx.RequestError as exc:
        logger.warning(
            "backend_tool_unreachable",
            extra={"extra_data": {"method": method, "path": path, "error": str(exc)}},
        )
        return {
            "error": True,
            "status_code": 503,
            "detail": f"Backend service temporarily unavailable calling {path}.",
        }

    logger.info(
        "backend_tool_call",
        extra={
            "extra_data": {
                "method": method,
                "path": path,
                "status_code": resp.status_code,
            }
        },
    )

    if resp.status_code >= 400:
        return {
            "error": True,
            "status_code": resp.status_code,
            "detail": resp.text[:300],
        }

    try:
        return resp.json()
    except ValueError:
        return {
            "error": True,
            "status_code": resp.status_code,
            "detail": "Backend returned a non-JSON response.",
        }