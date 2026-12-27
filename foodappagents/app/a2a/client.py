import uuid
from typing import Any

import httpx
from a2a.client import A2ACardResolver
from a2a.types import AgentCard as ProtoAgentCard

from app.a2a.schemas import A2ATaskResponse
from app.core.logging import get_logger, get_trace_id

logger = get_logger(__name__)

# Cache discovered A2A v1 protobuf AgentCards by base URL
_card_cache: dict[str, ProtoAgentCard] = {}


async def discover_agent(base_url: str, timeout: float = 10.0) -> ProtoAgentCard:
    """Discover and cache a remote agent's official A2A v1 card via A2ACardResolver."""
    url = base_url.rstrip("/")
    if url in _card_cache:
        return _card_cache[url]

    async with httpx.AsyncClient(timeout=timeout) as http_client:
        resolver = A2ACardResolver(httpx_client=http_client, base_url=url)
        card = await resolver.get_agent_card()

    _card_cache[url] = card
    logger.info(
        "a2a_agent_discovered",
        extra={"extra_data": {"agent_name": card.name, "url": url}},
    )
    return card


def _resolve_endpoint(card: ProtoAgentCard, base_url: str) -> str:
    """Read target endpoint URL from the official A2A v1 AgentCard."""
    if card.supported_interfaces:
        return card.supported_interfaces[0].url
    return f"{base_url.rstrip('/')}/a2a"


async def send_task(
    base_url: str,
    message: str,
    timeout: float = 20.0,
) -> A2ATaskResponse:
    """Discover remote agent with A2ACardResolver and send JSON-RPC `tasks/send`."""
    url = base_url.rstrip("/")
    card = await discover_agent(url, timeout=timeout)
    endpoint = _resolve_endpoint(card, url)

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
        resp = await client.post(endpoint, json=payload, headers=headers)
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
                "endpoint": endpoint,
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
