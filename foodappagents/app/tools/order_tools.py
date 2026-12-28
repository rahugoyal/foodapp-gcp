from langchain_core.tools import tool
from langgraph.types import interrupt

from app.approvals.store import get_approval_store
from app.core.logging import get_logger
from app.guardrails.policy_gate import check_cancellation
from app.tools.backend_client import backend_request, get_tool_user

logger = get_logger(__name__)


def _normalize_order_id(order_id: str) -> str:
    return (
        order_id.strip()
        .replace("\u2010", "-")
        .replace("\u2011", "-")
        .replace("\u2012", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )


def _is_approved(resume_value: object) -> bool:
    if isinstance(resume_value, dict):
        decisions = resume_value.get("decisions")
        if isinstance(decisions, list) and decisions:
            return str(decisions[0].get("type", "")).lower() == "approve"
        return str(resume_value.get("type", "")).lower() == "approve"
    return str(resume_value).lower() == "approve"


@tool
async def get_my_orders() -> dict:
    """List recent orders belonging to the currently logged-in customer (compact payload)."""
    user = get_tool_user()
    data = await backend_request("GET", f"/api/orders/user/{user.user_id}")
    if isinstance(data, dict) and data.get("error"):
        return data

    orders = data.get("orders", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
    compact = []
    for o in orders[:10]:
        if not isinstance(o, dict):
            continue
        item_names = [
            f"{it.get('quantity', 1)}x {it.get('name', 'Item')}"
            for it in (o.get("items") or [])[:5]
            if isinstance(it, dict)
        ]
        compact.append(
            {
                "order_id": o.get("order_id"),
                "status": o.get("status"),
                "total_amount": o.get("total_amount", o.get("amount")),
                "created_at": o.get("created_at"),
                "items": item_names,
            }
        )
    return {
        "total_orders": len(orders),
        "showing": len(compact),
        "orders": compact,
    }


@tool
async def get_order_details(order_id: str) -> dict:
    """Get full details and current status for one of the customer's orders."""
    return await backend_request("GET", f"/api/orders/{_normalize_order_id(order_id)}")


@tool
async def get_delivery_tracking(order_id: str) -> dict:
    """Get live delivery status, rider name, current location, and ETA for an order."""
    return await backend_request("GET", f"/api/delivery/order/{_normalize_order_id(order_id)}")


@tool
async def cancel_order(order_id: str) -> dict:
    """Cancel an order belonging to the customer (Policy 01 checked BEFORE human approval)."""
    clean_id = _normalize_order_id(order_id)
    order = await backend_request("GET", f"/api/orders/{clean_id}")
    if order.get("error"):
        return order

    order_status = order.get("status", "")
    decision = check_cancellation(order_status)
    logger.info(
        "policy_decision",
        extra={
            "extra_data": {
                "tool": "cancel_order",
                "order_id": clean_id,
                "order_status": order_status,
                "decision": decision.decision,
                "policy_id": decision.policy_id,
                "reason": decision.reason,
            }
        },
    )

    # 1. Policy DENY -> return immediately, never bother human support
    if decision.decision == "DENY":
        return {
            "cancelled": False,
            "decision": decision.decision,
            "policy_id": decision.policy_id,
            "reason": decision.reason,
        }

    # 2. Policy REQUIRE_HUMAN_APPROVAL -> pause for admin via LangGraph interrupt()
    approved_by_human = False
    if decision.decision == "REQUIRE_HUMAN_APPROVAL":
        resume_value = interrupt(
            {
                "action": "cancel_order",
                "order_id": clean_id,
                "order_status": order_status,
                "policy_id": decision.policy_id,
                "reason": decision.reason,
            }
        )
        if not _is_approved(resume_value):
            return {
                "cancelled": False,
                "decision": "REJECTED_BY_ADMIN",
                "policy_id": decision.policy_id,
                "reason": "Human support reviewed and declined this cancellation request.",
            }
        approved_by_human = True

    # 3. AUTO_ALLOW or admin-approved -> execute idempotently (never cancel twice on retry)
    idem_key = f"cancel:{clean_id}"
    store = get_approval_store()
    cached = store.get_idempotent_result(idem_key)
    if cached is not None:
        logger.info("idempotency_hit", extra={"extra_data": {"key": idem_key}})
        return cached

    updated = await backend_request(
        "PUT",
        "/api/orders/status",
        json_body={"order_id": clean_id, "status": "CANCELLED"},
        idempotency_key=idem_key,
    )
    if updated.get("error"):
        return updated

    response = {
        "cancelled": True,
        "order_id": clean_id,
        "approved_by_admin": approved_by_human,
        "policy_id": decision.policy_id,
        "message": (
            f"Order {clean_id} has been cancelled after human support approval."
            if approved_by_human
            else decision.reason
        ),
    }
    store.save_idempotent_result(idem_key, "cancel_order", response)
    return response


ORDER_TOOLS = [get_my_orders, get_order_details, get_delivery_tracking, cancel_order]