from functools import lru_cache

from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

from app.agents.prompts import SUPPORT_SYSTEM_PROMPT
from app.gateway.factory import get_chat_model
from app.guardrails.middleware import build_agent_middleware
from app.tools.order_tools import ORDER_TOOLS
from app.tools.payment_tools import PAYMENT_TOOLS


# Shared checkpointer for multi-turn memory & HITL pause/resume.
# Production upgrade: swap InMemorySaver() -> PostgresSaver(conn_string).
_checkpointer = InMemorySaver()


@lru_cache(maxsize=1)
def get_support_agent():
    """Build and cache the compiled FoodApp support agent graph."""
    model = get_chat_model(tier="default", temperature=0.2)
    tools = ORDER_TOOLS + PAYMENT_TOOLS
    middleware = build_agent_middleware(enable_hitl=True)

    return create_agent(
        model=model,
        tools=tools,
        system_prompt=SUPPORT_SYSTEM_PROMPT,
        middleware=middleware,
        checkpointer=_checkpointer,
        name="foodapp_support_agent",
    )