from langchain_core.tools import tool
from langgraph.types import interrupt

from app.approvals.store import get_approval_store
from app.core.config import get_settings
from app.core.logging import get_logger
from app.guardrails.policy_gate import check_refund
from app.tools.backend_client import backend_request, get_tool_user
from app.tools.order_tools import _is_approved, _normalize_order_id

logger = get_logger(__name__)


@tool
async def get_payment_status(order_id: str) -> dict:
    """Check payment status, amount paid, and transaction ID for an order."""
    return await backend_request("GET", f"/api/payments/{_normalize_order_id(order_id)}")


@tool
async def request_refund(order_id: str, reason: str) -> dict:
    """
    Request a refund for a paid order (Policy 02 checked BEFORE human approval).
    Never trusts a refund amount from the customer — always reads paid amount from payment-service.
    """
    clean_id = _normalize_order_id(order_id)
    payment = await backend_request("GET", f"/api/payments/{clean_id}")
    if payment.get("error"):
        return payment

    paid_amount = float(payment.get("amount", 0))
    payment_id = payment.get("payment_id", "")
    payment_status = payment.get("status", "")

    settings = get_settings()
    user = get_tool_user()
    store = get_approval_store()
    recent_claims = store.count_recent_refund_claims(
        user.user_id, days=settings.repeat_claim_window_days
    )

    decision = check_refund(
        requested_amount=paid_amount,
        paid_amount=paid_amount,
        payment_status=payment_status,
        recent_claims_count=recent_claims,
    )
    logger.info(
        "policy_decision",
        extra={
            "extra_data": {
                "tool": "request_refund",
                "order_id": clean_id,
                "paid_amount": paid_amount,
                "payment_status": payment_status,
                "recent_claims_7d": recent_claims,
                "decision": decision.decision,
                "policy_id": decision.policy_id,
                "reason": decision.reason,
            }
        },
    )

    # 1. Policy DENY -> return immediately, never bother human support
    if decision.decision == "DENY":
        return {
            "refunded": False,
            "decision": decision.decision,
            "policy_id": decision.policy_id,
            "reason": decision.reason,
            "refund_reason": reason,
        }

    # 2. Policy REQUIRE_HUMAN_APPROVAL -> pause for admin via LangGraph interrupt()
    approved_by_human = False
    if decision.decision == "REQUIRE_HUMAN_APPROVAL":
        resume_value = interrupt(
            {
                "action": "request_refund",
                "order_id": clean_id,
                "payment_id": payment_id,
                "amount": paid_amount,
                "refund_reason": reason,
                "policy_id": decision.policy_id,
                "reason": decision.reason,
            }
        )
        if not _is_approved(resume_value):
            return {
                "refunded": False,
                "decision": "REJECTED_BY_ADMIN",
                "policy_id": decision.policy_id,
                "reason": "Human support reviewed and declined this refund request.",
                "refund_reason": reason,
            }
        approved_by_human = True

    # 3. AUTO_ALLOW or admin-approved -> execute idempotently (never refund twice on retry)
    idem_key = f"refund:{payment_id}"
    cached = store.get_idempotent_result(idem_key)
    if cached is not None:
        logger.info("idempotency_hit", extra={"extra_data": {"key": idem_key}})
        return cached

    result = await backend_request(
        "POST",
        f"/api/payments/refund/{payment_id}",
        idempotency_key=idem_key,
    )
    if result.get("error"):
        return result

    store.record_refund_claim(user.user_id, clean_id, payment_id, paid_amount)

    response = {
        "refunded": True,
        "order_id": clean_id,
        "payment_id": payment_id,
        "amount": paid_amount,
        "approved_by_admin": approved_by_human,
        "policy_id": decision.policy_id,
        "message": (
            f"Refund of ₹{paid_amount:.2f} initiated after human support approval. "
            "Original source typically reflects within 3–5 business days."
            if approved_by_human
            else "Refund initiated. Original source typically reflects within 3–5 business days."
        ),
    }
    store.save_idempotent_result(idem_key, "request_refund", response)
    return response


PAYMENT_TOOLS = [get_payment_status, request_refund]