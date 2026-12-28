"""Tier 1 single-call fast path for simple POLICY_FAQ questions.

Skips the heavy DeepAgents supervisor + `task` delegation (~7,000 tokens) by:
  1. Running HybridPolicyStore (BM25 + fastembed + RRF) directly in Python (0 tokens).
  2. Calling the fast model ONCE with only the top-3 grounded policy snippets.

Multi-part questions (e.g. order + policy) still route through DeepAgents as usual.
"""

from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.prompts import SUPPORT_SYSTEM_PROMPT
from app.core.logging import get_logger
from app.gateway.factory import get_chat_model
from app.knowledge.hybrid_store import get_hybrid_policy_store

logger = get_logger(__name__)


async def answer_policy_faq_fast(question: str) -> str | None:
    """Return a grounded 2–4 sentence policy answer in 1 LLM call, or None to fall back."""
    try:
        chunks = get_hybrid_policy_store().search_chunks(question, top_k=3)
    except Exception:
        logger.exception("tier1_faq_retrieval_failed")
        return None

    if not chunks:
        return None

    evidence = "\n\n".join(
        f"[{c.policy_id} | {c.section}]\n{c.content}" for c in chunks
    )
    prompt = (
        f"{SUPPORT_SYSTEM_PROMPT}\n\n"
        "Answer the customer's policy question in 2–4 short sentences using ONLY the policy excerpts below. "
        "Cite the exact policy name. If the excerpts do not answer the question, say you don't have that exact policy detail.\n\n"
        f"POLICY EXCERPTS:\n{evidence}"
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
        logger.info(
            "tier1_faq_answered",
            extra={
                "extra_data": {
                    "sources": [c.policy_id for c in chunks],
                    "chunks": len(chunks),
                }
            },
        )
        return answer
    except Exception:
        logger.exception("tier1_faq_llm_failed")
        return None
