from deepagents import create_deep_agent
from langchain.agents.middleware import ModelRetryMiddleware

from app.agents.prompts import SUPPORT_SYSTEM_PROMPT
from app.gateway.factory import get_chat_model
from app.guardrails.middleware import build_agent_middleware
from app.tools.a2a_tools import A2A_TOOLS
from app.tools.order_tools import ORDER_TOOLS
from app.tools.payment_tools import PAYMENT_TOOLS
from app.tools.policy_tools import POLICY_TOOLS


def get_deep_support_agent(checkpointer):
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
    ]

    return create_deep_agent(
        model=supervisor_model,
        system_prompt=(
            f"{SUPPORT_SYSTEM_PROMPT}\n\n"
            "You are the Lead FoodApp Support Supervisor. "
            "For multi-part questions, decompose the request and delegate each part "
            "to the right subagent using the `task` tool: "
            "`order-specialist`, `payment-specialist`, or `policy-specialist`. "
            "Combine their findings into ONE concise 2–4 sentence answer."
        ),
        subagents=subagents,
        # Keep PII, retry, loop limits & summarization active;
        # HITL runs INSIDE cancel_order/request_refund AFTER policy_gate checks!
        middleware=build_agent_middleware(enable_hitl=False),
        checkpointer=checkpointer,
        name="foodapp_deep_supervisor",
    )