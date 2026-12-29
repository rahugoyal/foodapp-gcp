import json
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

import redis

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

MAX_STORED_MESSAGES = 100


@lru_cache(maxsize=1)
def _get_redis() -> redis.Redis:
    settings = get_settings()
    pool = redis.ConnectionPool(
        host=settings.redis_host,
        port=settings.redis_port,
        db=0,
        password=settings.redis_password,
        connection_class=redis.SSLConnection if settings.redis_ssl else redis.Connection,
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )
    return redis.Redis(connection_pool=pool)


def _key(user_id: str) -> str:
    return f"chat_history:{user_id}"


def get_chat_history(user_id: str) -> dict[str, Any]:
    """Return the user's persisted chat history (survives logout & restarts for 5 days)."""
    try:
        raw = _get_redis().get(_key(user_id))
        if not raw:
            return {"thread_id": None, "messages": []}
        data = json.loads(raw)
        return {
            "thread_id": data.get("thread_id"),
            "messages": data.get("messages", []),
        }
    except Exception as e:
        logger.warning("chat_history_read_failed", extra={"extra_data": {"error": str(e)}})
        return {"thread_id": None, "messages": []}


def append_chat_message(
    user_id: str,
    thread_id: str,
    text: str,
    is_user: bool,
    status: str = "completed",
) -> None:
    """Append a single message and refresh the 5-day TTL in Redis."""
    settings = get_settings()
    ttl_seconds = settings.chat_history_ttl_days * 24 * 60 * 60
    try:
        r = _get_redis()
        current = get_chat_history(user_id)
        messages: list[dict[str, Any]] = current["messages"]
        messages.append(
            {
                "text": text,
                "is_user": is_user,
                "status": status,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        # Keep only the most recent messages so the key stays small
        if len(messages) > MAX_STORED_MESSAGES:
            messages = messages[-MAX_STORED_MESSAGES:]

        payload = {"thread_id": thread_id, "messages": messages}
        r.setex(_key(user_id), ttl_seconds, json.dumps(payload))
    except Exception as e:
        logger.warning("chat_history_write_failed", extra={"extra_data": {"error": str(e)}})
