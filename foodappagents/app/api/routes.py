import os
import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from langgraph.types import Command

from app.agents.support_agent import get_support_agent
from app.api.schemas import ApprovalRequest, ChatRequest, ChatResponse
from app.core.auth import AuthUser, get_current_user
from app.core.chat_history import append_chat_message, get_chat_history
from app.core.config import get_settings
from app.core.logging import get_logger, set_request_context
from app.guardrails.input_guard import check_input
from app.tools.backend_client import set_tool_user

router = APIRouter()
logger = get_logger(__name__)


def _extract_reply(result: dict[str, Any]) -> str:
    messages = result.get("messages", [])
    if not messages:
        return "I couldn't generate a response. Please try again."
    last_content = getattr(messages[-1], "content", "")
    return str(last_content).strip() or "Done."


def _format_interrupts(interrupts: list[Any]) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    for item in interrupts:
        value = getattr(item, "value", item)
        if isinstance(value, dict):
            formatted.append(value)
        else:
            formatted.append({"detail": str(value)})
    return formatted


def _build_run_config(
    thread_id: str,
    trace_id: str,
    user_id: str,
    run_name: str,
) -> dict[str, Any]:
    """Build LangGraph run config with LangSmith tags & metadata for tracing."""
    settings = get_settings()
    return {
        "configurable": {"thread_id": thread_id},
        "run_name": run_name,
        "tags": [settings.environment, "foodapp-v1", run_name],
        "metadata": {
            "trace_id": trace_id,
            "user_id": user_id,
            "thread_id": thread_id,
            "llm_provider": settings.llm_provider,
            "model": settings.groq_model,
        },
    }


@router.get("/health")
def health() -> dict[str, str]:
    settings = get_settings()
    tracing_enabled = os.getenv("LANGSMITH_TRACING", "false").lower() == "true"
    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": settings.service_version,
        "llm_provider": settings.llm_provider,
        "langsmith_tracing": str(tracing_enabled).lower(),
    }


@router.get("/agent/chat/history")
def chat_history(user: AuthUser = Depends(get_current_user)) -> dict[str, Any]:
    """Return the authenticated user's persisted chat history (5-day retention)."""
    data = get_chat_history(user.user_id)
    return {
        "user_id": user.user_id,
        "thread_id": data["thread_id"],
        "messages": data["messages"],
    }


@router.post("/agent/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    user: AuthUser = Depends(get_current_user),
    x_request_id: str | None = Header(None),
) -> ChatResponse:
    start = time.perf_counter()
    trace_id = x_request_id or str(uuid.uuid4())
    thread_id = req.thread_id or f"{user.user_id}:{uuid.uuid4().hex[:8]}"

    # Bind request context for logs & tools (JWT never exposed to LLM!)
    set_request_context(trace_id=trace_id, user_id=user.user_id)
    set_tool_user(user)

    logger.info(
        "chat_started",
        extra={"extra_data": {"thread_id": thread_id, "message_len": len(req.message)}},
    )

    # Save user turn immediately (persists across logout for 5 days)
    append_chat_message(user.user_id, thread_id, req.message, is_user=True)

    # Pre-LLM guardrail (blocks obvious prompt injections at 0 token cost)
    guard = check_input(req.message)
    if not guard.allowed:
        latency_ms = int((time.perf_counter() - start) * 1000)
        reply = guard.blocked_reason or "Request blocked by policy."
        append_chat_message(user.user_id, thread_id, reply, is_user=False, status="blocked")
        logger.warning(
            "input_guard_blocked",
            extra={"extra_data": {"thread_id": thread_id, "latency_ms": latency_ms}},
        )
        return ChatResponse(
            trace_id=trace_id,
            thread_id=thread_id,
            status="blocked",
            reply=reply,
        )

    agent = get_support_agent()
    config = _build_run_config(
        thread_id=thread_id,
        trace_id=trace_id,
        user_id=user.user_id,
        run_name="agent_chat",
    )

    try:
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": guard.text}]},
            config=config,
        )
    except Exception:
        logger.exception("agent_invocation_failed")
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable")

    latency_ms = int((time.perf_counter() - start) * 1000)
    interrupts = result.get("__interrupt__")
    if interrupts:
        reply = (
            "This action requires approval before it runs. "
            "Please review the pending action details."
        )
        append_chat_message(user.user_id, thread_id, reply, is_user=False, status="awaiting_approval")
        logger.info(
            "agent_paused_for_hitl",
            extra={
                "extra_data": {
                    "thread_id": thread_id,
                    "latency_ms": latency_ms,
                    "pending_count": len(interrupts),
                }
            },
        )
        return ChatResponse(
            trace_id=trace_id,
            thread_id=thread_id,
            status="awaiting_approval",
            reply=reply,
            pending_actions=_format_interrupts(interrupts),
        )

    reply = _extract_reply(result)
    append_chat_message(user.user_id, thread_id, reply, is_user=False, status="completed")
    logger.info(
        "chat_completed",
        extra={"extra_data": {"thread_id": thread_id, "latency_ms": latency_ms}},
    )
    return ChatResponse(
        trace_id=trace_id,
        thread_id=thread_id,
        status="completed",
        reply=reply,
    )


@router.post("/agent/chat/approve", response_model=ChatResponse)
async def approve_action(
    req: ApprovalRequest,
    user: AuthUser = Depends(get_current_user),
    x_request_id: str | None = Header(None),
) -> ChatResponse:
    """
    Resume a paused Human-in-the-Loop tool call.
    TODO (production): require a support_admin role instead of customer JWT.
    """
    start = time.perf_counter()
    trace_id = x_request_id or str(uuid.uuid4())
    set_request_context(trace_id=trace_id, user_id=user.user_id)
    set_tool_user(user)

    agent = get_support_agent()
    config = _build_run_config(
        thread_id=req.thread_id,
        trace_id=trace_id,
        user_id=user.user_id,
        run_name=f"hitl_{req.decision}",
    )

    try:
        result = await agent.ainvoke(
            Command(resume={"decisions": [{"type": req.decision}]}),
            config=config,
        )
    except Exception:
        logger.exception("agent_resume_failed")
        raise HTTPException(status_code=502, detail="Could not resume approval request")

    reply = _extract_reply(result)
    append_chat_message(user.user_id, req.thread_id, reply, is_user=False, status="completed")
    latency_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "hitl_decision_completed",
        extra={
            "extra_data": {
                "thread_id": req.thread_id,
                "decision": req.decision,
                "latency_ms": latency_ms,
            }
        },
    )
    return ChatResponse(
        trace_id=trace_id,
        thread_id=req.thread_id,
        status="completed",
        reply=reply,
    )