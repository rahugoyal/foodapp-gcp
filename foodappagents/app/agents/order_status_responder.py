"""Tier 1 fast path for simple read-only ORDER_DELIVERY queries (~1.2s vs ~20s supervisor chain).

Skips the 5-hop supervisor/subagent delegation for questions like:
  - "Where is my latest order?"
  - "Show my recent orders"
  - "What is the status of my order?"
"""

from __future__ import annotations

import re

from app.core.logging import get_logger
from app.tools.backend_client import backend_request, get_tool_user

logger = get_logger(__name__)

_MUTATION_RE = re.compile(
    r"\b(cancel|refund|return|change|modify|complaint|late|missing|wrong|cold|spill)\b"
)


async def answer_order_status_fast(message: str) -> str | None:
    """Return a clean, grounded plain-text reply with 1 backend call (0 LLM hops!)."""
    low = message.lower()
    # Skip mutations/complaints (cancel/refund/late) — word boundary so "latest" isn't treated as "late"!
    if _MUTATION_RE.search(low):
        return None

    user = get_tool_user()
    data = await backend_request("GET", f"/api/orders/user/{user.user_id}")
    if isinstance(data, dict) and data.get("error"):
        return None

    orders = data.get("orders", []) if isinstance(data, dict) else []
    if not orders:
        return "You don't have any orders yet. Browse the menu to place your first order!"

    # Count-only question ("how many orders")
    if "how many" in low or "count" in low:
        latest = orders[0]
        return (
            f"You have {len(orders)} order(s) total. "
            f"Your latest order is {latest.get('order_id', 'N/A')} "
            f"({latest.get('status', 'UNKNOWN').replace('_', ' ')}, ₹{latest.get('total_amount', 0)})."
        )

    # Latest / status / tracking question
    if any(w in low for w in ("latest", "last", "recent", "where is", "status", "track")):
        latest = orders[0]
        oid = latest.get("order_id", "N/A")
        status = str(latest.get("status", "UNKNOWN")).replace("_", " ")
        total = latest.get("total_amount", 0)
        return (
            f"Your latest order {oid} is currently {status} (total ₹{total}). "
            "Open My Orders & Bookings for live tracking updates."
        )

    # General list ("show my orders" / "my orders")
    top = orders[:5]
    lines = [f"You have {len(orders)} order(s). Here are your most recent:"]
    for o in top:
        st = str(o.get("status", "UNKNOWN")).replace("_", " ")
        lines.append(f"• {o.get('order_id', 'N/A')}: {st} (₹{o.get('total_amount', 0)})")
    return "\n".join(lines)
