"""Tier 0 deterministic router (0 LLM tokens, <50ms).

Handles greetings, thanks, bye, and direct single-tool reads ("show my orders",
"my cart") without calling the classifier or DeepAgents supervisor.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.cache.faq_cache import normalize_query
from app.tools.backend_client import backend_request, get_tool_user

GREETINGS = {"hi", "hello", "hey", "hii", "hiii", "namaste", "good morning", "good evening", "good afternoon"}
THANKS = {"thanks", "thank you", "thx", "ty", "awesome", "great", "ok thanks", "okay thanks"}
CLOSINGS = {"bye", "goodbye", "ok", "okay", "got it", "cool", "done"}

ORDER_LIST_RE = re.compile(
    r"^(show|list|view|get|check)?\s*(my|all)?\s*(recent\s+)?orders\??$"
    r"|^how many orders( do i have)?\??$"
)
CART_VIEW_RE = re.compile(
    r"^(show|view|check|get|open)?\s*(my)?\s*cart\??$|^what s in my cart\??$|^whats in my cart\??$"
)


@dataclass(frozen=True)
class FastRouteResult:
    handled: bool
    reply: str = ""
    route: str = "tier0"


async def _format_my_orders() -> str:
    user = get_tool_user()
    data = await backend_request("GET", f"/api/orders/user/{user.user_id}")
    if data.get("error"):
        return "I couldn't fetch your orders right now. Please check the Orders screen in the app."
    orders = data.get("orders") if isinstance(data, dict) else data
    if not orders:
        return "You don't have any orders yet."
    lines = [f"You have {len(orders)} order(s). Recent orders:"]
    for o in orders[:5]:
        oid = o.get("order_id", "N/A")
        st = o.get("status", "UNKNOWN")
        amt = o.get("total_amount", o.get("amount", ""))
        amt_str = f" (₹{amt})" if amt != "" else ""
        lines.append(f"• {oid}: {st}{amt_str}")
    return "\n".join(lines)


async def _format_my_cart() -> str:
    user = get_tool_user()
    data = await backend_request("GET", f"/api/cart/{user.user_id}")
    if data.get("error"):
        return "I couldn't fetch your cart right now. Please open the Cart tab in the app."
    cart = data.get("cart", data) if isinstance(data, dict) else {}
    raw_items = cart.get("items") or {}
    items = list(raw_items.values()) if isinstance(raw_items, dict) else list(raw_items)
    if not items:
        return "Your cart is currently empty."
    lines = ["Here's what's in your cart:"]
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name", "Item")
        qty = item.get("quantity", 1)
        price = item.get("price", 0)
        lines.append(f"• {qty}x {name} — ₹{price}")
    total = cart.get("total", cart.get("total_amount"))
    if total is not None:
        lines.append(f"Total: ₹{total}")
    return "\n".join(lines)


async def try_fast_route(message: str) -> FastRouteResult:
    """Return a 0-token deterministic reply when safe & exact, else handled=False."""
    norm = normalize_query(message)
    if not norm:
        return FastRouteResult(handled=False)

    if norm in GREETINGS:
        return FastRouteResult(
            handled=True,
            reply=(
                "Hi! I'm FoodApp's support assistant. I can help with your orders, "
                "delivery tracking, payments, refunds, menu search, cart, or policies."
            ),
            route="tier0_greeting",
        )

    if norm in THANKS:
        return FastRouteResult(
            handled=True,
            reply="You're welcome! Let me know if you need anything else with your orders or account.",
            route="tier0_thanks",
        )

    if norm in CLOSINGS:
        return FastRouteResult(
            handled=True,
            reply="Got it! I'm here anytime you need help with FoodApp.",
            route="tier0_closing",
        )

    if ORDER_LIST_RE.match(norm):
        return FastRouteResult(
            handled=True,
            reply=await _format_my_orders(),
            route="tier0_orders",
        )

    if CART_VIEW_RE.match(norm):
        return FastRouteResult(
            handled=True,
            reply=await _format_my_cart(),
            route="tier0_cart",
        )

    return FastRouteResult(handled=False)
