from typing import Any

from langchain.agents.middleware import (
    AgentMiddleware,
    HumanInTheLoopMiddleware,
    InterruptOnConfig,
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    PIIMiddleware,
    SummarizationMiddleware,
    ToolCallLimitMiddleware,
)

from app.gateway.factory import get_chat_model


def build_agent_middleware(
    enable_hitl: bool = True,
    sensitive_tools: dict[str, bool | InterruptOnConfig] | None = None,
) -> list[AgentMiddleware[Any, Any]]:
    """
    Production middleware stack built on LangChain v1 primitives.

    Plug directly into:
        create_agent(model=..., tools=..., middleware=build_agent_middleware())
    """
    fast_llm = get_chat_model(tier="fast", temperature=0.0)

    stack: list[AgentMiddleware[Any, Any]] = [
        # 1. Built-in PII protection (Luhn-validated credit cards + emails)
        PIIMiddleware(
            "credit_card",
            strategy="mask",
            apply_to_input=True,
            apply_to_output=True,
            apply_to_tool_results=True,
        ),
        PIIMiddleware(
            "email",
            strategy="redact",
            apply_to_input=True,
            apply_to_output=True,
        ),
        # Custom detectors on top of LangChain's built-in PIIMiddleware
        PIIMiddleware(
            "indian_phone",
            detector=r"\b[6-9]\d{9}\b",
            strategy="redact",
            apply_to_input=True,
            apply_to_output=True,
        ),
        PIIMiddleware(
            "otp_or_cvv",
            detector=r"(?i)\b(otp|cvv|cvc|pin)\s*[:=-]?\s*\d{3,6}\b",
            strategy="redact",
            apply_to_input=True,
            apply_to_output=True,
        ),

        # 2. Prevent infinite agent loops & runaway Groq bills
        ModelCallLimitMiddleware(run_limit=6, exit_behavior="end"),
        ToolCallLimitMiddleware(run_limit=8, exit_behavior="continue"),

        # 3. Automatic exponential-backoff retry on transient LLM errors (429 / timeout)
        ModelRetryMiddleware(max_retries=2, backoff_factor=2.0, initial_delay=1.0),

        # 4. Compact long chats using your faster 20b model (saves free-tier tokens!)
        SummarizationMiddleware(
            model=fast_llm,
            trigger=("messages", 12),
            keep=("messages", 6),
        ),
    ]

    # 5. Built-in Human-in-the-Loop pause before high-risk write tools
    if enable_hitl:
        if sensitive_tools is not None:
            interrupt_config = sensitive_tools
        else:
            interrupt_config = {
                "request_refund": True,
                "cancel_order": True,
            }
        stack.append(
            HumanInTheLoopMiddleware(
                interrupt_on=interrupt_config,
                description_prefix="FoodApp policy check: approval required before running",
            )
        )

    return stack