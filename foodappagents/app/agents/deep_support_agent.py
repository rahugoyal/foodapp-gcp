from deepagents import create_deep_agent
from langchain.agents.middleware import ModelRetryMiddleware

from app.agents.prompts import SUPPORT_SYSTEM_PROMPT
from app.gateway.factory import get_chat_model
from app.guardrails.middleware import build_agent_middleware
from app.tools.a2a_tools import A2A_TOOLS
from app.tools.booking_tools import BOOKING_TOOLS
from app.tools.cart_tools import CART_TOOLS
from app.tools.order_tools import ORDER_TOOLS
from app.tools.payment_tools import PAYMENT_TOOLS
from app.tools.policy_tools import POLICY_TOOLS
from app.tools.user_tools import USER_TOOLS


def get_deep_support_agent(checkpointer, menu_tools: list | None = None):
    """
    V3 Hybrid Supervisor using `deepagents` (create_deep_agent).

    - Decomposes multipart questions into sub-tasks automatically
    - Delegates each sub-task to an isolated, least-privilege subagent
    - Reuses ALL existing guardrails, BM25 RAG, A2A tool, HITL, & SQLite checkpointer
    """
    supervisor_model = get_chat_model(tier="default", temperature=0.2)
    fast_model = get_chat_model(tier="fast", temperature=0.0)
    subagent_retry = [ModelRetryMiddleware(max_retries=2, backoff_factor=1.5, initial_delay=0.5)]

    subagents = [
        {
            "name": "order-specialist",
            "description": (
                "Checks order history, order status, delivery tracking/ETA, cancels eligible orders, "
                "and queries the remote Restaurant Kitchen Agent over A2A for live prep times or stock."
            ),
            "system_prompt": (
                f"{SUPPORT_SYSTEM_PROMPT}\n\n"
                "ROLE: Order & Delivery Specialist. Always call tools for live data. "
                "Use ask_restaurant_agent for kitchen stock or prep delay questions."
            ),
            "model": fast_model,
            "tools": ORDER_TOOLS + A2A_TOOLS,
            "middleware": subagent_retry,
        },
        {
            "name": "payment-specialist",
            "description": (
                "Checks payment status, transaction IDs, failed payments, and processes "
                "policy-checked refund requests."
            ),
            "system_prompt": (
                f"{SUPPORT_SYSTEM_PROMPT}\n\n"
                "ROLE: Payment & Refund Specialist. Always verify payment status via tool before replying."
            ),
            "model": fast_model,
            "tools": PAYMENT_TOOLS,
            "middleware": subagent_retry,
        },
        {
            "name": "policy-specialist",
            "description": (
                "Searches FoodApp's official .md and .pdf policy documents (BM25 RAG) for "
                "cancellation fees, refund SLAs, delay rules, coupons, veg/non-veg policy, or privacy."
            ),
            "system_prompt": (
                f"{SUPPORT_SYSTEM_PROMPT}\n\n"
                "ROLE: Policy FAQ Specialist. ALWAYS call search_policies and cite the exact policy_id."
            ),
            "model": fast_model,
            "tools": POLICY_TOOLS,
            "middleware": subagent_retry,
        },
        {
            "name": "menu-cart-specialist",
            "description": (
                "Discovers open restaurants and menus, checks/books/lists/cancels dining table reservations, "
                "searches live FoodApp dishes (price/veg filters), views or updates the cart, places confirmed "
                "cart orders, reads/updates/deletes customer food preferences and profile, and checks or "
                "redeems loyalty reward points."
            ),
            "system_prompt": (
                f"{SUPPORT_SYSTEM_PROMPT}\n\n"
                "ROLE: Menu, Restaurants, Bookings, Cart, Preferences & Rewards Specialist. "
                "Always call live tools (search_restaurants, get_restaurant_menu, search_dishes, get_menu_item, "
                "get_table_slots, get_my_bookings, get_my_rewards, get_my_preferences) — never guess prices, "
                "availability, slot status, or points. "
                "For write actions that commit money or reservations (place_cart_order, book_table, "
                "cancel_table_booking, redeem_rewards), ALWAYS call with confirmed=False first to show a clear "
                "preview and wait for explicit customer confirmation before calling with confirmed=True."
            ),
            "model": fast_model,
            "tools": list(menu_tools or []) + BOOKING_TOOLS + CART_TOOLS + USER_TOOLS,
            "middleware": subagent_retry,
        },
    ]

    return create_deep_agent(
        model=supervisor_model,
        system_prompt=(
            f"{SUPPORT_SYSTEM_PROMPT}\n\n"
            "You are the Lead FoodApp Support Supervisor. "
            "For multi-part questions, decompose the request and delegate each part "
            "to the right subagent using the `task` tool: "
            "`order-specialist` (orders, delivery tracking, cancellation, restaurant kitchen A2A), "
            "`payment-specialist` (payments, refunds), "
            "`policy-specialist` (official FoodApp policies & FAQs), or "
            "`menu-cart-specialist` (restaurants, dishes, table slots/booking/cancel, cart, checkout, "
            "profile, food preferences, loyalty rewards & point redemption). "
            "When sub-tasks are genuinely independent reads (e.g., checking order status AND refund policy), "
            "call multiple `task` tools in parallel in a single turn. "
            "Keep dependent steps sequential (e.g., search_dishes before add_to_cart, or check order before cancelling). "
            "Combine their findings into ONE concise 2–4 sentence answer."
        ),
        subagents=subagents,
        # Keep PII, retry, loop limits & summarization active;
        # HITL runs INSIDE cancel_order/request_refund AFTER policy_gate checks!
        middleware=build_agent_middleware(enable_hitl=False),
        checkpointer=checkpointer,
        name="foodapp_deep_supervisor",
    )