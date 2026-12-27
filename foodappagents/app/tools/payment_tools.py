from langchain_core.tools import tool

from app.core.logging import get_logger
from app.guardrails.policy_gate import check_refund
from app.tools.backend_client import backend_request

logger = get_logger(__name__)


@tool
async def get_payment_status(order_id: str) -> dict:
    """Check payment status, amount paid, and transaction ID for an order."""
    return await backend_request("GET", f"/api/payments/{order_id}")


@tool
async def request_refund(order_id: str, reason: str) -> dict:
    """
    Request a refund for a paid order (enforces Policy 02).
    Never trusts a refund amount from the customer — always reads paid amount from payment-service.
    """
    payment = await backend_request("GET", f"/api/payments/{order_id}")
    if payment.get("error"):
        return payment

    paid_amount = float(payment.get("amount", 0))
    payment_id = payment.get("payment_id", "")
    payment_status = payment.get("status", "")

    decision = check_refund(
        requested_amount=paid_amount,
        paid_amount=paid_amount,
        payment_status=payment_status,
        recent_claims_count=0,  # TODO: wire real 7-day claim count from DB
    )
    logger.info(
        "policy_decision",
        extra={
            "extra_data": {
                "tool": "request_refund",
                "order_id": order_id,
                "paid_amount": paid_amount,
                "payment_status": payment_status,
                "decision": decision.decision,
                "policy_id": decision.policy_id,
                "reason": decision.reason,
            }
        },
    )
    if decision.decision != "AUTO_ALLOW":
        return {
            "refunded": False,
            "decision": decision.decision,
            "policy_id": decision.policy_id,
            "reason": decision.reason,
            "refund_reason": reason,
        }

    result = await backend_request("POST", f"/api/payments/refund/{payment_id}")
    if result.get("error"):
        return result

    return {
        "refunded": True,
        "order_id": order_id,
        "payment_id": payment_id,
        "amount": paid_amount,
        "policy_id": decision.policy_id,
        "message": "Refund initiated. Original source typically reflects within 3–5 business days.",
    }


PAYMENT_TOOLS = [get_payment_status, request_refund]