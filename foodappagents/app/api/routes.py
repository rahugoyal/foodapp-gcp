import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from langgraph.types import Command

from app.agents.support_agent import get_support_agent
from app.api.schemas import ApprovalRequest, ChatRequest, ChatResponse
from app.core.auth import AuthUser, get_current_user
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


@router.get("/health")
def health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": settings.service_version,
        "llm_provider": settings.llm_provider,
    }


@router.post("/agent/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    user: AuthUser = Depends(get_current_user),
    x_request_id: str | None = Header(None),
) -> ChatResponse:
    trace_id = x_request_id or str(uuid.uuid4())
    thread_id = req.thread_id or f"{user.user_id}:{uuid.uuid4().hex[:8]}"

    # Bind request context for logs & tools (JWT never exposed to LLM!)
    set_request_context(trace_id=trace_id, user_id=user.user_id)
    set_tool_user(user)

    # Pre-LLM guardrail (blocks obvious prompt injections at 0 token cost)
    guard = check_input(req.message)
    if not guard.allowed:
        logger.warning("input_guard_blocked")
        return ChatResponse(
            trace_id=trace_id,
            thread_id=thread_id,
            status="blocked",
            reply=guard.blocked_reason or "Request blocked by policy.",
        )

    agent = get_support_agent()
    config = {"configurable": {"thread_id": thread_id}}

    try:
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": guard.text}]},
            config=config,
        )
    except Exception:
        logger.exception("agent_invocation_failed")
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable")

    interrupts = result.get("__interrupt__")
    if interrupts:
        logger.info("agent_paused_for_hitl", extra={"extra_data": {"thread_id": thread_id}})
        return ChatResponse(
            trace_id=trace_id,
            thread_id=thread_id,
            status="awaiting_approval",
            reply=(
                "This action requires approval before it runs. "
                "Please review the pending action details."
            ),
            pending_actions=_format_interrupts(interrupts),
        )

    return ChatResponse(
        trace_id=trace_id,
        thread_id=thread_id,
        status="completed",
        reply=_extract_reply(result),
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
    trace_id = x_request_id or str(uuid.uuid4())
    set_request_context(trace_id=trace_id, user_id=user.user_id)
    set_tool_user(user)

    agent = get_support_agent()
    config = {"configurable": {"thread_id": req.thread_id}}

    try:
        result = await agent.ainvoke(
            Command(resume={"decisions": [{"type": req.decision}]}),
            config=config,
        )
    except Exception:
        logger.exception("agent_resume_failed")
        raise HTTPException(status_code=502, detail="Could not resume approval request")

    return ChatResponse(
        trace_id=trace_id,
        thread_id=req.thread_id,
        status="completed",
        reply=_extract_reply(result),
    )