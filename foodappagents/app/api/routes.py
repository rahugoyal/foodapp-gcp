import json
import os
import re
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any, Literal

from pathlib import Path
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, StreamingResponse
from google.protobuf.json_format import MessageToDict
from langgraph.types import Command

from app.agents.classifier import classify_message
from app.agents.rule_based_router import try_fast_route
from app.agents.policy_faq_responder import answer_policy_faq_fast
from app.agents.order_status_responder import answer_order_status_fast
from app.agents.conversation_responder import answer_conversation_fast
from app.api.schemas import ChatRequest, ChatResponse
from app.cache.faq_cache import get_faq_cache
from app.core.auth import AuthUser, decode_token, get_current_user
from app.core.chat_history import append_chat_message, get_chat_history
from app.core.config import get_settings
from app.core.logging import get_logger, set_request_context
from app.guardrails.input_guard import check_input
from app.observability.metrics import get_metrics
from app.tools.backend_client import set_tool_user
from app.approvals.store import get_approval_store

router = APIRouter()
logger = get_logger(__name__)

# Local-dev token cache so an admin resuming a HITL thread can call backend on the customer's behalf.
# Production upgrade: replace with an internal service-to-service token scoped to record["user_id"].
_pending_user_contexts: dict[str, AuthUser] = {}


_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)


def _strip_thinking(text: str) -> str:
    """Strip internal <think>...</think> reasoning blocks, middleware summaries, and raw ** markdown."""
    cleaned = text
    if "<think" in cleaned.lower():
        cleaned = _THINK_BLOCK_RE.sub("", cleaned)
        if "<think" in cleaned.lower():
            cleaned = re.split(r"<think[^>]*>", cleaned, maxsplit=1, flags=re.IGNORECASE)[0]
    if "<reasoning" in cleaned.lower():
        cleaned = re.sub(r"<reasoning>.*?</reasoning>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    # Never leak raw Markdown bold asterisks on mobile plain-text bubbles
    cleaned = cleaned.replace("**", "")
    return cleaned.strip()


def _extract_reply(result: dict[str, Any]) -> str:
    messages = result.get("messages", [])
    if not messages:
        return "I couldn't generate a response. Please try again."
    last_content = _strip_thinking(str(getattr(messages[-1], "content", "")).strip())
    if not last_content:
        return "Done."
    # Never expose raw provider errors, org IDs, rate-limit messages, or billing URLs to customers
    low = last_content.lower()
    if any(
        marker in low
        for marker in (
            "model call failed after",
            "ratelimiterror",
            "rate limit reached",
            "tokens per minute",
            "console.groq.com",
            "need more tokens",
        )
    ):
        logger.warning("masked_raw_llm_error_reply", extra={"extra_data": {"raw": last_content[:300]}})
        return (
            "Our AI assistant is briefly busy right now. "
            "Please try again in a few seconds, or check the Orders screen for live status."
        )
    return last_content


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
        "recursion_limit": 60,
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


@router.get("/agent/metrics")
def agent_metrics_json() -> dict[str, Any]:
    """Human-readable LLMOps metrics snapshot (latency percentiles, hit rates, versions)."""
    return get_metrics().snapshot()


@router.get("/metrics", response_class=PlainTextResponse, include_in_schema=False)
def prometheus_metrics() -> PlainTextResponse:
    """Prometheus-format metrics endpoint for Grafana / Cloud Monitoring."""
    return PlainTextResponse(get_metrics().to_prometheus(), media_type="text/plain; version=0.0.4")


@router.get("/.well-known/agent-card.json")
@router.get("/.well-known/agent.json")
def agent_card() -> dict[str, Any]:
    """Official A2A v1 AgentCard generated by a2a-sdk."""
    settings = get_settings()
    public_url = os.getenv("AGENT_PUBLIC_URL", "http://localhost:8009").rstrip("/")
    card = AgentCard(
        name="FoodApp Support Agent",
        description=(
            "Customer support agent for order tracking, cancellations, "
            "payments, refunds, and FoodApp policy FAQs."
        ),
        version=settings.service_version,
        supported_interfaces=[
            AgentInterface(
                url=f"{public_url}/agent/chat",
                protocol_binding="HTTP+JSON",
                protocol_version="1.0",
            )
        ],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[
            AgentSkill(
                id="order_delivery",
                name="Order & Delivery Support",
                description="Order history, status, tracking, cancellation, and live kitchen checks.",
                tags=["orders", "delivery", "tracking"],
            ),
            AgentSkill(
                id="payment_refund",
                name="Payments & Refunds",
                description="Payment status and policy-gated HITL refunds.",
                tags=["payments", "refunds"],
            ),
            AgentSkill(
                id="policy_faq",
                name="Policy FAQ (BM25 RAG)",
                description="BM25 RAG search over official .md and .pdf FoodApp policies.",
                tags=["policy", "faq", "rag"],
            ),
        ],
    )
    return MessageToDict(card)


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
    raw_thread_id = (req.thread_id or "").strip()
    thread_id = (
        raw_thread_id
        if raw_thread_id and raw_thread_id.lower() != "null"
        else f"{user.user_id}:{uuid.uuid4().hex[:8]}"
    )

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
        get_metrics().record_request("blocked_input_guard", latency_ms)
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

    # Layer 2 guardrail: fast 20b safety + scope check (catches paraphrased attacks!)
    # Includes last 4 turns from Redis so follow-ups ("cancel it", "refund that") keep context.
    recent_msgs = get_chat_history(user.user_id)["messages"][-4:]
    context_text = "\n".join(
        f"{'Customer' if m.get('is_user') else 'Agent'}: {str(m.get('text', ''))[:200]}"
        for m in recent_msgs
    )
    try:
        triage = await classify_message(context_text or guard.text)
    except Exception:
        latency_ms = int((time.perf_counter() - start) * 1000)
        get_metrics().record_request("classifier_error", latency_ms, is_error=True)
        logger.exception("classifier_failed")
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable")
    if not triage.is_safe or triage.intent == "UNSAFE":
        latency_ms = int((time.perf_counter() - start) * 1000)
        get_metrics().record_request("blocked_classifier", latency_ms)
        reply = (
            "I can't override FoodApp policies or process unauthorized requests. "
            "How can I help with your order, payment, or delivery?"
        )
        append_chat_message(user.user_id, thread_id, reply, is_user=False, status="blocked")
        logger.warning(
            "classifier_blocked",
            extra={"extra_data": {"thread_id": thread_id, "reason": triage.reason, "latency_ms": latency_ms}},
        )
        return ChatResponse(
            trace_id=trace_id,
            thread_id=thread_id,
            status="blocked",
            reply=reply,
        )

    if triage.intent == "OUT_OF_SCOPE":
        latency_ms = int((time.perf_counter() - start) * 1000)
        get_metrics().record_request("out_of_scope", latency_ms)
        reply = (
            "I'm FoodApp's support assistant, so I can only help with "
            "orders, deliveries, payments, refunds, and FoodApp policies."
        )
        append_chat_message(user.user_id, thread_id, reply, is_user=False, status="completed")
        logger.info(
            "classifier_out_of_scope",
            extra={"extra_data": {"thread_id": thread_id, "latency_ms": latency_ms}},
        )
        return ChatResponse(
            trace_id=trace_id,
            thread_id=thread_id,
            status="completed",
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
        latency_ms = int((time.perf_counter() - start) * 1000)
        get_metrics().record_request("agent_error", latency_ms, is_error=True)
        logger.exception("agent_invocation_failed")
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable")

    latency_ms = int((time.perf_counter() - start) * 1000)
    interrupts = result.get("__interrupt__")
    if interrupts:
        get_metrics().record_request("awaiting_approval", latency_ms)
        pending_actions = _format_interrupts(interrupts)
        _pending_user_contexts[thread_id] = user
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
    get_metrics().record_request("tier2_deep", latency_ms)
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


def _sse_event(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload)}\n\n"


_TOOL_STATUS_LABELS: dict[str, str] = {
    "get_my_orders": "Fetching your orders...",
    "get_order_details": "Checking order details...",
    "get_delivery_tracking": "Tracking your delivery...",
    "cancel_order": "Submitting cancellation request...",
    "get_payment_status": "Checking payment status...",
    "request_refund": "Submitting refund request...",
    "search_policies": "Searching FoodApp policies...",
    "ask_restaurant_agent": "Checking with restaurant kitchen...",
    "get_profile": "Checking your profile...",
    "get_my_preferences": "Checking your food preferences...",
    "update_my_preferences": "Saving your food preferences...",
    "delete_my_preferences": "Removing your food preferences...",
    "get_my_rewards": "Checking your rewards balance...",
    "redeem_rewards": "Checking reward redemption...",
    "list_categories": "Loading menu categories...",
    "search_dishes": "Searching the menu...",
    "get_menu_item": "Checking dish price & availability...",
    "search_restaurants": "Finding open restaurants...",
    "get_restaurant_menu": "Loading restaurant menu...",
    "get_table_slots": "Checking available table slots...",
    "get_my_bookings": "Fetching your table reservations...",
    "book_table": "Processing your table reservation...",
    "cancel_table_booking": "Processing booking cancellation...",
    "get_nutrition_info": "Checking nutrition & allergen info...",
    "get_cart": "Checking your cart...",
    "add_to_cart": "Adding item to your cart...",
    "update_cart_item": "Updating your cart...",
    "remove_cart_item": "Removing item from your cart...",
    "place_cart_order": "Preparing your order...",
}

_SUBAGENT_LABELS: dict[str, str] = {
    "order-specialist": "Order Specialist",
    "payment-specialist": "Payment Specialist",
    "policy-specialist": "Policy Specialist",
    "menu-cart-specialist": "Menu & Cart Specialist",
}


def _describe_tool_start(tool_name: str, tool_input: Any) -> str | None:
    if tool_name == "task":
        subagent = ""
        if isinstance(tool_input, dict):
            subagent = str(tool_input.get("subagent_type", "")).strip()
        label = _SUBAGENT_LABELS.get(subagent, subagent or "specialist agent")
        return f"Consulting {label}..."
    return _TOOL_STATUS_LABELS.get(tool_name)


def _extract_state_interrupts(state: Any) -> list[Any]:
    interrupts: list[Any] = []
    for task in getattr(state, "tasks", ()) or ():
        for item in getattr(task, "interrupts", ()) or ():
            interrupts.append(item)
    return interrupts


def _summarize_tool_input(tool_name: str, tool_input: Any) -> str:
    if isinstance(tool_input, dict):
        if tool_name == "task":
            subagent = str(tool_input.get("subagent_type", "")).strip()
            return f"delegate → {subagent or 'specialist'}"
        parts = [f"{k}={str(v)[:32]}" for k, v in tool_input.items() if k and v is not None and v != {}]
        return ", ".join(parts)[:90]
    return str(tool_input or "")[:90]


def _summarize_tool_output(tool_name: str, raw_output: Any) -> str:
    # Unwrap LangGraph Command(update={'messages': [ToolMessage(content=...)]}) returned by subagents
    update = getattr(raw_output, "update", None)
    if isinstance(update, dict):
        msgs = update.get("messages")
        if isinstance(msgs, list) and msgs:
            raw_output = msgs[-1]

    content = getattr(raw_output, "content", raw_output)
    if isinstance(content, str):
        stripped = content.strip()
        try:
            content = json.loads(stripped)
        except Exception:
            return stripped.replace("\n", " ")[:180] or "done"

    if isinstance(content, dict):
        if content.get("error"):
            status_code = content.get("status_code", "")
            return f"error {status_code}: {str(content.get('detail') or content.get('error'))[:60]}".strip()
        if "decision" in content:
            return f"policy={content.get('decision')} ({str(content.get('reason', ''))[:50]})"
        if "status" in content and "order_id" in content:
            return f"{content.get('order_id')} status={content.get('status')}"
        if "orders" in content and isinstance(content["orders"], list):
            return f"{len(content['orders'])} orders found"
        if "results" in content and isinstance(content["results"], list):
            return f"{len(content['results'])} policy matches"
        if "cancelled" in content:
            return "cancelled=true" if content["cancelled"] else f"cancelled=false ({content.get('reason', '')[:45]})"
        if "refunded" in content:
            return "refunded=true" if content["refunded"] else f"refunded=false ({content.get('reason', '')[:45]})"
        return ", ".join(f"{k}={str(v)[:20]}" for k, v in list(content.items())[:3])[:90]

    if isinstance(content, list):
        return f"{len(content)} items returned"
    return str(content)[:90]


def _sanitize_thread_id(raw: str | None, user_id: str) -> str:
    cleaned = (raw or "").strip()
    if cleaned and cleaned.lower() != "null":
        return cleaned
    return f"{user_id}:{uuid.uuid4().hex[:8]}"


@router.post("/agent/chat/stream")
async def chat_stream(
    req: ChatRequest,
    request: Request,
    user: AuthUser = Depends(get_current_user),
    x_request_id: str | None = Header(None),
) -> StreamingResponse:
    """SSE streaming endpoint emitting live AI step updates before the final reply."""
    start = time.perf_counter()
    trace_id = x_request_id or str(uuid.uuid4())
    thread_id = _sanitize_thread_id(req.thread_id, user.user_id)
    agent = request.app.state.agent

    async def event_generator() -> AsyncIterator[str]:
        set_request_context(trace_id=trace_id, user_id=user.user_id)
        set_tool_user(user)
        last_status = ""

        def emit_status(stage: str, text: str) -> str | None:
            nonlocal last_status
            if not text or text == last_status:
                return None
            last_status = text
            return _sse_event({"type": "status", "stage": stage, "text": text})

        logger.info(
            "chat_stream_started",
            extra={
                "extra_data": {
                    "thread_id": thread_id,
                    "message_len": len(req.message),
                    "query": req.message[:200],
                }
            },
        )
        append_chat_message(user.user_id, thread_id, req.message, is_user=True)

        # Stage 1: Fast regex guardrail
        if ev := emit_status("guardrails", "Checking request safety..."):
            yield ev
        guard = check_input(req.message)
        if not guard.allowed:
            latency_ms = int((time.perf_counter() - start) * 1000)
            get_metrics().record_request("blocked_input_guard", latency_ms)
            reply = guard.blocked_reason or "Request blocked by policy."
            append_chat_message(user.user_id, thread_id, reply, is_user=False, status="blocked")
            logger.warning(
                "input_guard_blocked",
                extra={"extra_data": {"thread_id": thread_id, "latency_ms": latency_ms}},
            )
            yield _sse_event(
                {
                    "type": "done",
                    "trace_id": trace_id,
                    "thread_id": thread_id,
                    "status": "blocked",
                    "reply": reply,
                    "pending_actions": [],
                }
            )
            return

        # Stage 1b: Tier 0 deterministic router (0 LLM tokens, <50ms!)
        fast = await try_fast_route(guard.text)
        if fast.handled:
            latency_ms = int((time.perf_counter() - start) * 1000)
            get_metrics().record_request("tier0_rule", latency_ms)
            append_chat_message(user.user_id, thread_id, fast.reply, is_user=False, status="completed")
            logger.info(
                "fast_route_completed",
                extra={"extra_data": {"thread_id": thread_id, "route": fast.route, "latency_ms": latency_ms}},
            )
            yield _sse_event(
                {
                    "type": "done",
                    "trace_id": trace_id,
                    "thread_id": thread_id,
                    "status": "completed",
                    "reply": fast.reply,
                    "pending_actions": [],
                }
            )
            return

        # Stage 1c: Public FAQ exact + semantic cache (0 LLM tokens, <20ms!)
        cached_reply, hit_kind = get_faq_cache().get(guard.text)
        if cached_reply:
            latency_ms = int((time.perf_counter() - start) * 1000)
            get_metrics().record_request(f"faq_{hit_kind}", latency_ms)
            append_chat_message(user.user_id, thread_id, cached_reply, is_user=False, status="completed")
            logger.info(
                "faq_cache_completed",
                extra={"extra_data": {"thread_id": thread_id, "kind": hit_kind, "latency_ms": latency_ms}},
            )
            yield _sse_event(
                {
                    "type": "done",
                    "trace_id": trace_id,
                    "thread_id": thread_id,
                    "status": "completed",
                    "reply": cached_reply,
                    "pending_actions": [],
                }
            )
            return

        # Stage 2: Fast LLM classifier with recent Redis context
        if ev := emit_status("triage", "Understanding your request..."):
            yield ev
        recent_msgs = get_chat_history(user.user_id)["messages"][-4:]
        context_text = "\n".join(
            f"{'Customer' if m.get('is_user') else 'Agent'}: {str(m.get('text', ''))[:200]}"
            for m in recent_msgs
        )
        try:
            triage = await classify_message(context_text or guard.text)
        except Exception:
            latency_ms = int((time.perf_counter() - start) * 1000)
            get_metrics().record_request("classifier_error", latency_ms, is_error=True)
            logger.exception("classifier_stream_failed")
            yield _sse_event(
                {
                    "type": "error",
                    "text": "AI service temporarily unavailable. Please try again.",
                }
            )
            return
        if not triage.is_safe or triage.intent == "UNSAFE":
            latency_ms = int((time.perf_counter() - start) * 1000)
            get_metrics().record_request("blocked_classifier", latency_ms)
            reply = (
                "I can't override FoodApp policies or process unauthorized requests. "
                "How can I help with your order, payment, or delivery?"
            )
            append_chat_message(user.user_id, thread_id, reply, is_user=False, status="blocked")
            logger.warning(
                "classifier_blocked",
                extra={"extra_data": {"thread_id": thread_id, "reason": triage.reason, "latency_ms": latency_ms}},
            )
            yield _sse_event(
                {
                    "type": "done",
                    "trace_id": trace_id,
                    "thread_id": thread_id,
                    "status": "blocked",
                    "reply": reply,
                    "pending_actions": [],
                }
            )
            return

        if triage.intent == "OUT_OF_SCOPE":
            latency_ms = int((time.perf_counter() - start) * 1000)
            get_metrics().record_request("out_of_scope", latency_ms)
            reply = (
                "I'm FoodApp's support assistant, so I can only help with "
                "orders, deliveries, payments, refunds, and FoodApp policies."
            )
            append_chat_message(user.user_id, thread_id, reply, is_user=False, status="completed")
            logger.info(
                "classifier_out_of_scope",
                extra={"extra_data": {"thread_id": thread_id, "latency_ms": latency_ms}},
            )
            yield _sse_event(
                {
                    "type": "done",
                    "trace_id": trace_id,
                    "thread_id": thread_id,
                    "status": "completed",
                    "reply": reply,
                    "pending_actions": [],
                }
            )
            return

        # Stage 2b: Tier 1 single-call fast path for pure POLICY_FAQ (~700 tokens vs ~7,000!)
        if triage.intent == "POLICY_FAQ":
            if ev := emit_status("search_policies", "Searching FoodApp policies..."):
                yield ev
            faq_reply = await answer_policy_faq_fast(guard.text)
            if faq_reply:
                latency_ms = int((time.perf_counter() - start) * 1000)
                get_metrics().record_request("tier1_faq", latency_ms)
                get_faq_cache().set(guard.text, faq_reply)
                append_chat_message(user.user_id, thread_id, faq_reply, is_user=False, status="completed")
                logger.info(
                    "tier1_faq_completed",
                    extra={"extra_data": {"thread_id": thread_id, "latency_ms": latency_ms}},
                )
                yield _sse_event(
                    {
                        "type": "done",
                        "trace_id": trace_id,
                        "thread_id": thread_id,
                        "status": "completed",
                        "reply": faq_reply,
                        "pending_actions": [],
                    }
                )
                return

        # Stage 2c: Tier 1 zero-LLM-hop fast path for simple read-only ORDER_DELIVERY lookups (~200ms vs ~20s!)
        if triage.intent == "ORDER_DELIVERY" and triage.complexity == "simple":
            order_reply = await answer_order_status_fast(guard.text)
            if order_reply:
                latency_ms = int((time.perf_counter() - start) * 1000)
                get_metrics().record_request("tier1_order", latency_ms)
                append_chat_message(user.user_id, thread_id, order_reply, is_user=False, status="completed")
                logger.info(
                    "tier1_order_completed",
                    extra={"extra_data": {"thread_id": thread_id, "latency_ms": latency_ms}},
                )
                yield _sse_event(
                    {
                        "type": "done",
                        "trace_id": trace_id,
                        "thread_id": thread_id,
                        "status": "completed",
                        "reply": order_reply,
                        "pending_actions": [],
                    }
                )
                return

        # Stage 2d: Lightweight fast-model path for simple CONVERSATION follow-ups
        if triage.intent == "CONVERSATION" and triage.complexity == "simple":
            conv_reply = await answer_conversation_fast(guard.text, get_chat_history(user.user_id)["messages"])
            if conv_reply:
                latency_ms = int((time.perf_counter() - start) * 1000)
                get_metrics().record_request("tier1_fast", latency_ms)
                append_chat_message(user.user_id, thread_id, conv_reply, is_user=False, status="completed")
                logger.info(
                    "simple_conversation_completed",
                    extra={"extra_data": {"thread_id": thread_id, "latency_ms": latency_ms}},
                )
                yield _sse_event(
                    {
                        "type": "done",
                        "trace_id": trace_id,
                        "thread_id": thread_id,
                        "status": "completed",
                        "reply": conv_reply,
                        "pending_actions": [],
                    }
                )
                return

        # Do not overwrite a paused HITL checkpoint if this thread still has a pending approval
        pending_for_thread = [
            item for item in get_approval_store().list_pending()
            if item.get("thread_id") == thread_id
        ]
        if pending_for_thread:
            approval_id = pending_for_thread[0]["approval_id"]
            reply = (
                f"Your previous request ({approval_id}) is still awaiting human support approval. "
                "Please wait for our team to review it so we don't interrupt it."
            )
            append_chat_message(user.user_id, thread_id, reply, is_user=False, status="awaiting_approval")
            yield _sse_event(
                {
                    "type": "done",
                    "trace_id": trace_id,
                    "thread_id": thread_id,
                    "status": "awaiting_approval",
                    "reply": reply,
                    "pending_actions": [],
                }
            )
            return

        # Stage 3: Stream live tool/subagent progress from DeepAgents
        if ev := emit_status("planning", "Planning the best steps..."):
            yield ev

        config = _build_run_config(
            thread_id=thread_id,
            trace_id=trace_id,
            user_id=user.user_id,
            run_name="agent_chat_stream",
        )

        try:
            active_tool_depth = 0
            streamed_tokens: list[str] = []
            model_step = 0
            in_think_block = False

            async for event in agent.astream_events(
                {"messages": [{"role": "user", "content": guard.text}]},
                config=config,
                version="v2",
            ):
                kind = event.get("event")
                name = str(event.get("name", ""))
                data = event.get("data", {}) or {}

                if kind == "on_chat_model_start":
                    model_step += 1
                    in_think_block = False
                    role = "supervisor" if active_tool_depth == 0 else "subagent"
                    logger.info(
                        "agent_trace_step",
                        extra={
                            "extra_data": {
                                "step": "model_start",
                                "seq": model_step,
                                "role": role,
                                "tool_depth": active_tool_depth,
                            }
                        },
                    )
                    if active_tool_depth == 0 and model_step > 1:
                        if ev := emit_status("synthesizing", "Writing your answer..."):
                            yield ev

                elif kind == "on_tool_start":
                    active_tool_depth += 1
                    # Clear any pre-tool planning/reasoning text that may have streamed
                    if streamed_tokens:
                        streamed_tokens.clear()
                        yield _sse_event({"type": "token_reset"})
                    tool_input = data.get("input")
                    summary = _summarize_tool_input(name, tool_input)
                    logger.info(
                        "agent_trace_step",
                        extra={
                            "extra_data": {
                                "step": "tool_call",
                                "tool": name,
                                "input_summary": summary,
                            }
                        },
                    )
                    label = _describe_tool_start(name, tool_input)
                    if label and (ev := emit_status(name, label)):
                        yield ev

                elif kind == "on_tool_end":
                    active_tool_depth = max(0, active_tool_depth - 1)
                    summary = _summarize_tool_output(name, data.get("output"))
                    logger.info(
                        "agent_trace_step",
                        extra={
                            "extra_data": {
                                "step": "tool_result",
                                "tool": name,
                                "result_summary": summary,
                            }
                        },
                    )
                    if name in _TOOL_STATUS_LABELS:
                        if ev := emit_status("synthesizing", "Reviewing results..."):
                            yield ev

                elif kind == "on_chat_model_stream" and active_tool_depth == 0:
                    # NEVER stream internal middleware LLM calls (e.g. SummarizationMiddleware!)
                    meta = event.get("metadata") or {}
                    lg_node = str(meta.get("langgraph_node", "")).lower()
                    if "summariz" in lg_node or "middleware" in lg_node:
                        continue
                    chunk = data.get("chunk")
                    if chunk is None or getattr(chunk, "tool_call_chunks", None):
                        continue
                    content = getattr(chunk, "content", "")
                    if isinstance(content, str) and content:
                        low_c = content.lower()
                        if "<think>" in low_c or "<reasoning>" in low_c:
                            in_think_block = True
                        if in_think_block:
                            if "</think>" in low_c:
                                in_think_block = False
                                content = re.split(r"</think>", content, maxsplit=1, flags=re.IGNORECASE)[-1]
                            elif "</reasoning>" in low_c:
                                in_think_block = False
                                content = re.split(r"</reasoning>", content, maxsplit=1, flags=re.IGNORECASE)[-1]
                            else:
                                continue
                        # Never stream internal session summary headers or raw rate-limit errors
                        if any(
                            m in low_c
                            for m in (
                                "## session intent",
                                "## summary",
                                "rate limit reached",
                                "tokens per minute",
                                "console.groq.com",
                                "ratelimiterror",
                            )
                        ):
                            in_think_block = True
                            if streamed_tokens:
                                streamed_tokens.clear()
                                yield _sse_event({"type": "token_reset"})
                            continue
                        content = content.replace("**", "")
                        if content:
                            streamed_tokens.append(content)
                            yield _sse_event({"type": "token", "text": content})

            state = await agent.aget_state(config)
        except Exception:
            latency_ms = int((time.perf_counter() - start) * 1000)
            get_metrics().record_request("agent_error", latency_ms, is_error=True)
            logger.exception("agent_stream_failed")
            yield _sse_event(
                {
                    "type": "error",
                    "text": "AI service temporarily unavailable. Please try again.",
                }
            )
            return

        latency_ms = int((time.perf_counter() - start) * 1000)
        interrupts = _extract_state_interrupts(state)
        if interrupts:
            get_metrics().record_request("awaiting_approval", latency_ms)
            pending_actions = _format_interrupts(interrupts)
            _pending_user_contexts[thread_id] = user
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
                        "reply": reply[:400],
                    }
                },
            )
            yield _sse_event(
                {
                    "type": "done",
                    "trace_id": trace_id,
                    "thread_id": thread_id,
                    "status": "awaiting_approval",
                    "reply": reply,
                    "pending_actions": pending_actions,
                }
            )
            return

        values = getattr(state, "values", {}) or {}
        reply = _extract_reply(values)
        get_metrics().record_request("tier2_deep", latency_ms)
        # Cache ONLY public, user-independent POLICY_FAQ answers (never private order/payment data!)
        if triage.intent == "POLICY_FAQ" and reply and "briefly busy" not in reply.lower():
            get_faq_cache().set(guard.text, reply)
        append_chat_message(user.user_id, thread_id, reply, is_user=False, status="completed")
        logger.info(
            "chat_stream_completed",
            extra={
                "extra_data": {
                    "thread_id": thread_id,
                    "latency_ms": latency_ms,
                    "reply": reply[:400],
                }
            },
        )
        yield _sse_event(
            {
                "type": "done",
                "trace_id": trace_id,
                "thread_id": thread_id,
                "status": "completed",
                "reply": reply,
                "pending_actions": [],
            }
        )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _require_admin(
    authorization: str | None = Header(None),
    x_admin_key: str | None = Header(None),
) -> str:
    """Authorize support_admin via verified JWT Bearer token (preferred) or legacy X-Admin-Key."""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
        user = decode_token(token)
        if user.role != "support_admin":
            raise HTTPException(status_code=403, detail="Requires support_admin role")
        return user.email or user.user_id

    settings = get_settings()
    if x_admin_key and x_admin_key == settings.admin_api_key:
        return "support_admin"
    raise HTTPException(status_code=403, detail="Admin access required")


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

    customer_user = _pending_user_contexts.get(record["thread_id"])
    if customer_user is None:
        raise HTTPException(
            status_code=409,
            detail="Customer session token unavailable (server restarted). Ask customer to retry.",
        )
    set_tool_user(customer_user)

    agent = request.app.state.agent
    config = {"configurable": {"thread_id": record["thread_id"]}}
    try:
        result = await agent.ainvoke(
            Command(resume={"decisions": [{"type": decision}]}),
            config=config,
        )
    except Exception:
        logger.exception("admin_approval_resume_failed")
        raise HTTPException(status_code=502, detail="Failed to resume approval. Please try again.")
    new_status = "APPROVED" if decision == "approve" else "REJECTED"
    store.mark_decided(approval_id, new_status, admin)
    _pending_user_contexts.pop(record["thread_id"], None)
    reply = _extract_reply(result)
    append_chat_message(record["user_id"], record["thread_id"], reply, is_user=False, status="completed")
    logger.info(
        "admin_approval_decided",
        extra={
            "extra_data": {
                "thread_id": record["thread_id"],
                "approval_id": approval_id,
                "decision": new_status,
                "decided_by": admin,
                "reply": reply[:400],
            }
        },
    )
    return {
        "approval_id": approval_id,
        "status": new_status,
        "reply": reply,
    }