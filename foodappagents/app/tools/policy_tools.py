from typing import Any

from langchain_core.tools import tool

from app.core.logging import get_logger
from app.knowledge.hybrid_store import get_hybrid_policy_store

logger = get_logger(__name__)


@tool
def search_policies(query: str, top_k: int = 3) -> dict[str, Any]:
    """
    Search FoodApp's official policy documents (.md and .pdf) using BM25.
    Call this tool for questions about cancellation fees, refund rules/SLAs,
    delivery delays, coupons, veg/non-veg complaints, rider safety, or privacy.
    """
    try:
        store = get_hybrid_policy_store()
        chunks = store.search_chunks(query, top_k=min(max(top_k, 1), 5))
    except Exception as exc:
        logger.exception("policy_rag_search_failed")
        return {
            "found": False,
            "error": True,
            "message": f"Policy search temporarily unavailable: {exc}",
            "results": [],
        }

    logger.info(
        "policy_rag_search",
        extra={
            "extra_data": {
                "query": query,
                "hits": len(chunks),
                "sources": [
                    {
                        "policy_id": c.policy_id,
                        "policy_version": c.policy_version,
                        "effective_date": c.effective_date,
                        "section": c.section,
                        "format": c.source_format,
                        "score": c.score,
                    }
                    for c in chunks
                ],
            }
        },
    )

    if not chunks:
        return {
            "found": False,
            "message": "No matching policy section found.",
            "results": [],
        }

    return {
        "found": True,
        "results": [
            {
                "policy_id": c.policy_id,
                "policy_version": c.policy_version,
                "effective_date": c.effective_date,
                "citation": f"{c.policy_id} ({c.policy_version}, effective {c.effective_date}) — {c.section}",
                "title": c.title,
                "section": c.section,
                "source_format": c.source_format,
                "score": c.score,
                "content": c.content,
            }
            for c in chunks
        ],
    }


POLICY_TOOLS = [search_policies]