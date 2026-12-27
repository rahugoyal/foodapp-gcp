import uuid
from typing import Any

import httpx

from app.a2a.schemas import A2ATaskResponse, AgentCard
from app.core.logging import get_logger, get_trace_id

logger = get_logger(__name__)

# Simple in-memory cache so we don't re-fetch /.well-known/agent.json on every call
_card_cache: dict[str, AgentCard] = {}


async def discover_agent(base_url: str, timeout: float = 10.0) -> AgentCard:
    """Fetch and cache a remote agent's identity card from /.well-known/agent.json."""
    url = base_url.rstrip("/")
    if url in _card_cache:
        return _card_cache[url]

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.get(f"{url}/.well-known/agent.json")
        resp.raise_for_status()
        card = AgentCard.model_validate(resp.json())

    _card_cache[url] = card
    logger.info(
        "a2a_agent_discovered",
        extra={"extra_data": {"agent_name": card.name, "url": url}},
    )
    return card


async def send_task(
    base_url: str,
    message: str,
    timeout: float = 20.0,
) -> A2ATaskResponse:
    """Discover remote agent, send JSON-RPC 2.0 `tasks/send`, and return normalized reply."""
    url = base_url.rstrip("/")
    card = await discover_agent(url, timeout=timeout)

    task_id = f"task-{uuid.uuid4().hex[:8]}"
    payload: dict[str, Any] = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tasks/send",
        "params": {
            "id": task_id,
            "message": {
                "role": "user",
                "parts": [{"type": "text", "text": message}],
            },
        },
    }
    headers = {"X-Request-ID": get_trace_id()}

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(f"{url}{card.endpoint}", json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    result = data.get("result", {})
    parts = result.get("message", {}).get("parts", [])
    reply = " ".join(p.get("text", "") for p in parts if p.get("type") == "text").strip()
    state = result.get("status", {}).get("state", "unknown")

    logger.info(
        "a2a_task_completed",
        extra={
            "extra_data": {
                "remote_agent": card.name,
                "task_id": task_id,
                "state": state,
            }
        },
    )
    return A2ATaskResponse(
        task_id=task_id,
        state=state,
        agent_name=card.name,
        reply=reply or "No response from remote agent.",
        metadata=result.get("metadata", {}),
    )