import os
import time
import uuid
from typing import Any, Literal

from pathlib import Path
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from langgraph.types import Command

from app.api.schemas import ApprovalRequest, ChatRequest, ChatResponse
from app.core.auth import AuthUser, get_current_user
from app.core.chat_history import append_chat_message, get_chat_history
from app.core.config import get_settings
from app.core.logging import get_logger, set_request_context
from app.guardrails.input_guard import check_input
from app.tools.backend_client import set_tool_user
from app.approvals.store import get_approval_store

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
        "tags": [settings.environment, "foodapp-v2", run_name],
        "metadata": {
            "trace_id": trace_id,
            "user_id": user_id,
            "thread_id": thread_id,
            "llm_provider": settings.llm_provider,
            "model": settings.groq_model,
        },
    }


ADMIN_HTML_PATH = Path(__file__).resolve().parent / "admin.html"


@router.get("/admin", response_class=HTMLResponse, include_in_schema=False)
def admin_dashboard() -> HTMLResponse:
    """Simple local support admin dashboard for Human-in-the-Loop approvals."""
    return HTMLResponse(ADMIN_HTML_PATH.read_text(encoding="utf-8"))


@router.get("/.well-known/agent.json")
def agent_card() -> dict[str, Any]:
    """A2A (Agent-to-Agent) discovery card for future multi-agent cloud calls."""
    settings = get_settings()
    return {
        "name": "FoodApp Support Agent",
        "description": (
            "Customer support agent for order tracking, cancellations, "
            "payments, refunds, and FoodApp policy FAQs."
        ),
        "version": settings.service_version,
        "protocol": "a2a-draft",
        "authentication": {"schemes": ["bearer_jwt"]},
        "skills": [
            {"id": "order_delivery", "description": "Order history, status, tracking, cancellation"},
            {"id": "payment_refund", "description": "Payment status and HITL-gated refunds"},
            {"id": "policy_faq", "description": "BM25 RAG search over official .md and .pdf policies"},
        ],
        "endpoints": {
            "chat": "/agent/chat",
            "history": "/agent/chat/history",
            "approvals": "/agent/approvals",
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
    request: Request,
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

    agent = request.app.state.agent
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
        pending_actions = _format_interrupts(interrupts)
        approval_id = get_approval_store().create(
            thread_id=thread_id,
            user_id=user.user_id,
            pending_actions=pending_actions,
        )
        reply = (
            f"Your request ({approval_id}) requires human support approval before it runs. "
            "Our team will review it shortly."
        )
        append_chat_message(user.user_id, thread_id, reply, is_user=False, status="awaiting_approval")
        logger.info(
            "agent_paused_for_hitl",
            extra={
                "extra_data": {
                    "thread_id": thread_id,
                    "approval_id": approval_id,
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
            pending_actions=pending_actions,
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
    request: Request,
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

    agent = request.app.state.agent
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

def _require_admin(x_admin_key: str | None = Header(None)) -> str:
    settings = get_settings()
    if not x_admin_key or x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=403, detail="Admin access required")
    return "support_admin"


@router.get("/agent/approvals")
def list_pending_approvals(_admin: str = Depends(_require_admin)):
    store = get_approval_store()
    pending = store.list_pending()
    return {"count": len(pending), "approvals": pending}


@router.post("/agent/approvals/{approval_id}/decide")
async def decide_approval(
    approval_id: str,
    decision: Literal["approve", "reject"],
    request: Request,
    admin: str = Depends(_require_admin),
):
    store = get_approval_store()
    record = store.get(approval_id)
    if not record:
        raise HTTPException(status_code=404, detail="Approval not found")
    if record["status"] != "PENDING":
        raise HTTPException(status_code=400, detail=f"Already {record['status']}")

    agent = request.app.state.agent
    config = {"configurable": {"thread_id": record["thread_id"]}}
    result = await agent.ainvoke(
        Command(resume={"decisions": [{"type": decision}]}),
        config=config,
    )
    new_status = "APPROVED" if decision == "approve" else "REJECTED"
    store.mark_decided(approval_id, new_status, admin)
    return {
        "approval_id": approval_id,
        "status": new_status,
        "reply": _extract_reply(result),
    }