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


def _map_error_code(status_code: int) -> str:
    """Map HTTP status codes to stable typed tool error codes."""
    if status_code in (401, 403):
        return "AUTH_DENIED"
    if status_code == 404:
        return "NOT_FOUND"
    if status_code == 409:
        return "CONFLICT"
    if status_code == 429:
        return "RATE_LIMITED"
    if status_code == 504:
        return "TIMEOUT"
    if status_code >= 500:
        return "UNAVAILABLE"
    return "BACKEND_ERROR"


# Shared connection-pooled client (reuses TCP/TLS keep-alive across tool calls -> saves ~150-400ms/call)
_shared_client: httpx.AsyncClient | None = None


def _get_shared_client(timeout_seconds: float) -> httpx.AsyncClient:
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.AsyncClient(
            timeout=timeout_seconds,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _shared_client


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
        client = _get_shared_client(settings.backend_timeout_seconds)
        resp = await client.request(method, url, headers=headers, json=json_body)
    except httpx.TimeoutException:
        logger.warning(
            "backend_tool_timeout",
            extra={"extra_data": {"method": method, "path": path}},
        )
        return {
            "error": True,
            "error_code": "TIMEOUT",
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
            "error_code": "UNAVAILABLE",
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
            "error_code": _map_error_code(resp.status_code),
            "status_code": resp.status_code,
            "detail": resp.text[:300],
        }

    try:
        return resp.json()
    except ValueError:
        return {
            "error": True,
            "error_code": "BAD_RESPONSE",
            "status_code": resp.status_code,
            "detail": "Backend returned a non-JSON response.",
        }