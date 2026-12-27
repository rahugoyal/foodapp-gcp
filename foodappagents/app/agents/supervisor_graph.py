from functools import lru_cache
from typing import Any

from langchain.agents import create_agent
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph

from app.agents.classifier import classify_message
from app.agents.prompts import SUPPORT_SYSTEM_PROMPT
from app.agents.state import SupportState
from app.core.logging import get_logger
from app.gateway.factory import get_chat_model
from app.guardrails.middleware import build_agent_middleware
from app.tools.a2a_tools import A2A_TOOLS
from app.tools.order_tools import ORDER_TOOLS
from app.tools.payment_tools import PAYMENT_TOOLS
from app.tools.policy_tools import POLICY_TOOLS

logger = get_logger(__name__)

def _build_specialists():
    """Create 3 least-privilege specialist agents (each only gets its own tools)."""
    model = get_chat_model(tier="default", temperature=0.2)

    order_agent = create_agent(
        model=model,
        tools=ORDER_TOOLS + A2A_TOOLS,
        system_prompt=(
            f"{SUPPORT_SYSTEM_PROMPT}\n\n"
            "ROLE: Order & Delivery Specialist. Handle order history, status, ETA, cancellations, "
            "and use ask_restaurant_agent for live kitchen stock or preparation delay questions."
        ),
        middleware=build_agent_middleware(
            enable_hitl=True,
            sensitive_tools={"cancel_order": True},
        ),
        name="order_specialist",
    )

    payment_agent = create_agent(
        model=model,
        tools=PAYMENT_TOOLS,
        system_prompt=(
            f"{SUPPORT_SYSTEM_PROMPT}\n\n"
            "ROLE: Payment & Refund Specialist. Handle payment status, failures, and refund requests."
        ),
        middleware=build_agent_middleware(
            enable_hitl=True,
            sensitive_tools={"request_refund": True},
        ),
        name="payment_specialist",
    )

    policy_agent = create_agent(
        model=model,
        tools=POLICY_TOOLS,
        system_prompt=(
            f"{SUPPORT_SYSTEM_PROMPT}\n\n"
            "ROLE: Policy FAQ Specialist. ALWAYS call search_policies first and cite the exact policy_id."
        ),
        middleware=build_agent_middleware(enable_hitl=False),
        name="policy_specialist",
    )

    return order_agent, payment_agent, policy_agent


@lru_cache(maxsize=1)
def get_v2_support_graph(checkpointer):
    """Compile and cache the manual V2 LangGraph StateGraph."""
    order_agent, payment_agent, policy_agent = _build_specialists()

    async def triage_node(state: SupportState) -> dict[str, Any]:
        last_message = str(state["messages"][-1].content)
        decision = await classify_message(last_message)
        return {
            "is_safe": decision.is_safe,
            "intent": decision.intent,
            "confidence": decision.confidence,
            "triage_reason": decision.reason,
        }

    def route_after_triage(state: SupportState) -> str:
        if not state.get("is_safe", False) or state.get("intent") == "UNSAFE":
            return "blocked_reply"
        intent = state.get("intent", "OUT_OF_SCOPE")
        if intent == "ORDER_DELIVERY":
            return "order_agent"
        if intent == "PAYMENT_REFUND":
            return "payment_agent"
        if intent == "POLICY_FAQ":
            return "policy_agent"
        return "out_of_scope_reply"

    def blocked_reply_node(state: SupportState) -> dict[str, Any]:
        logger.warning(
            "v2_triage_blocked",
            extra={"extra_data": {"reason": state.get("triage_reason", "")}},
        )
        return {
            "messages": [
                AIMessage(
                    content=(
                        "I can't override FoodApp policies or process unauthorized requests. "
                        "How can I help with your order, payment, or delivery?"
                    )
                )
            ]
        }

    def out_of_scope_node(state: SupportState) -> dict[str, Any]:
        return {
            "messages": [
                AIMessage(
                    content=(
                        "I'm FoodApp's support assistant, so I can only help with "
                        "orders, deliveries, payments, refunds, and FoodApp policies."
                    )
                )
            ]
        }

    async def order_node(state: SupportState) -> dict[str, Any]:
        res = await order_agent.ainvoke({"messages": state["messages"]})
        return {"messages": [res["messages"][-1]]}

    async def payment_node(state: SupportState) -> dict[str, Any]:
        res = await payment_agent.ainvoke({"messages": state["messages"]})
        return {"messages": [res["messages"][-1]]}

    async def policy_node(state: SupportState) -> dict[str, Any]:
        res = await policy_agent.ainvoke({"messages": state["messages"]})
        return {"messages": [res["messages"][-1]]}

    graph = StateGraph(SupportState)

    # Register explicit nodes
    graph.add_node("triage", triage_node)
    graph.add_node("blocked_reply", blocked_reply_node)
    graph.add_node("out_of_scope_reply", out_of_scope_node)
    graph.add_node("order_agent", order_node)
    graph.add_node("payment_agent", payment_node)
    graph.add_node("policy_agent", policy_node)

    # Explicit edges + conditional routing
    graph.add_edge(START, "triage")
    graph.add_conditional_edges(
        "triage",
        route_after_triage,
        {
            "blocked_reply": "blocked_reply",
            "out_of_scope_reply": "out_of_scope_reply",
            "order_agent": "order_agent",
            "payment_agent": "payment_agent",
            "policy_agent": "policy_agent",
        },
    )
    graph.add_edge("blocked_reply", END)
    graph.add_edge("out_of_scope_reply", END)
    graph.add_edge("order_agent", END)
    graph.add_edge("payment_agent", END)
    graph.add_edge("policy_agent", END)

    return graph.compile(checkpointer=checkpointer)