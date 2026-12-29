"""Lightweight single-call responder for simple CONVERSATION follow-ups.

Answers questions like "what did I ask in my last message?" or "summarize our chat"
using the fast model + recent Redis chat history (~300 tokens vs ~7,000 in DeepAgents).
"""

from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.prompts import SUPPORT_SYSTEM_PROMPT
from app.core.logging import get_logger
from app.gateway.factory import get_chat_model

logger = get_logger(__name__)


async def answer_conversation_fast(question: str, recent_messages: list[dict]) -> str | None:
    """Answer a simple meta-chat question from Redis history in 1 fast LLM call."""
    if not recent_messages:
        return None

    transcript = "\n".join(
        f"{'Customer' if m.get('is_user') else 'Assistant'}: {str(m.get('text', ''))[:240]}"
        for m in recent_messages[-8:]
    )
    prompt = (
        f"{SUPPORT_SYSTEM_PROMPT}\n\n"
        "Answer the customer's question about the current conversation directly from the transcript below "
        "in 1–3 concise sentences. Do not invent messages that are not in the transcript.\n\n"
        f"RECENT CONVERSATION:\n{transcript}"
    )

    try:
        llm = get_chat_model(tier="fast", temperature=0.0)
        resp = await llm.ainvoke(
            [
                SystemMessage(content=prompt),
                HumanMessage(content=question),
            ]
        )
        answer = str(getattr(resp, "content", "")).strip()
        if not answer:
            return None
        logger.info("conversation_fast_answered", extra={"extra_data": {"history_count": len(recent_messages)}})
        return answer
    except Exception:
        logger.exception("conversation_fast_failed")
        return None
