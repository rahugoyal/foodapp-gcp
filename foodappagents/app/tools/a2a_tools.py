from typing import Any

from langchain_core.tools import tool

from app.a2a.client import send_task
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@tool
async def ask_restaurant_agent(question: str) -> dict[str, Any]:
    """
    Delegate a kitchen/dish question to the remote Restaurant Kitchen Agent over A2A.
    Use this for live dish stock, oven/kitchen load, or real-time preparation delays
    (e.g., 'Is Mutton Biryani in stock?', 'How long is Pizza taking right now?').
    """
    settings = get_settings()
    try:
        res = await send_task(
            base_url=settings.restaurant_agent_url,
            message=question,
            timeout=settings.llm_timeout_seconds,
        )
        return {
            "remote_agent": res.agent_name,
            "task_id": res.task_id,
            "state": res.state,
            "answer": res.reply,
        }
    except Exception as e:
        logger.warning(
            "a2a_delegation_failed",
            extra={"extra_data": {"url": settings.restaurant_agent_url, "error": str(e)}},
        )
        return {
            "error": True,
            "message": "The restaurant kitchen agent is currently unavailable.",
        }


A2A_TOOLS = [ask_restaurant_agent]
