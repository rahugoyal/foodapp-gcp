from langchain_core.tools import tool

from app.core.logging import get_logger
from app.guardrails.policy_gate import check_cancellation
from app.tools.backend_client import backend_request, get_tool_user

logger = get_logger(__name__)


@tool
async def get_my_orders() -> dict:
    """List all orders belonging to the currently logged-in customer."""
    user = get_tool_user()
    return await backend_request("GET", f"/api/orders/user/{user.user_id}")


@tool
async def get_order_details(order_id: str) -> dict:
    """Get full details and current status for one of the customer's orders."""
    return await backend_request("GET", f"/api/orders/{order_id}")


@tool
async def get_delivery_tracking(order_id: str) -> dict:
    """Get live delivery status, rider name, current location, and ETA for an order."""
    return await backend_request("GET", f"/api/delivery/order/{order_id}")


@tool
async def cancel_order(order_id: str) -> dict:
    """Cancel an order belonging to the customer (enforces Policy 01)."""
    order = await backend_request("GET", f"/api/orders/{order_id}")
    if order.get("error"):
        return order

    decision = check_cancellation(order.get("status", ""))
    logger.info(
        "policy_decision",
        extra={
            "extra_data": {
                "tool": "cancel_order",
                "order_id": order_id,
                "order_status": order.get("status", ""),
                "decision": decision.decision,
                "policy_id": decision.policy_id,
                "reason": decision.reason,
            }
        },
    )
    if decision.decision != "AUTO_ALLOW":
        return {
            "cancelled": False,
            "decision": decision.decision,
            "policy_id": decision.policy_id,
            "reason": decision.reason,
        }

    updated = await backend_request(
        "PUT",
        "/api/orders/status",
        json_body={"order_id": order_id, "status": "CANCELLED"},
    )
    if updated.get("error"):
        return updated

    return {
        "cancelled": True,
        "order_id": order_id,
        "policy_id": decision.policy_id,
        "message": decision.reason,
    }


ORDER_TOOLS = [get_my_orders, get_order_details, get_delivery_tracking, cancel_order]