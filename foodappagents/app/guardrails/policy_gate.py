from dataclasses import dataclass
from typing import Literal

from app.core.config import get_settings

DecisionType = Literal["AUTO_ALLOW", "REQUIRE_HUMAN_APPROVAL", "DENY"]


@dataclass(frozen=True)
class PolicyDecision:
    decision: DecisionType
    policy_id: str
    reason: str


def check_cancellation(order_status: str) -> PolicyDecision:
    """Deterministic rule from Policy 01 (01_order_cancellation_policy)."""
    status = order_status.upper()

    if status == "PLACED":
        return PolicyDecision(
            decision="AUTO_ALLOW",
            policy_id="01_order_cancellation_policy",
            reason="Orders in PLACED status can be cancelled for free (₹0 fee).",
        )
    if status in {"CONFIRMED", "PREPARING"}:
        return PolicyDecision(
            decision="REQUIRE_HUMAN_APPROVAL",
            policy_id="01_order_cancellation_policy",
            reason=f"Orders in {status} status require human support review for cancellation.",
        )
    if status == "CANCELLED":
        return PolicyDecision(
            decision="DENY",
            policy_id="01_order_cancellation_policy",
            reason="This order is already cancelled.",
        )
    return PolicyDecision(
        decision="DENY",
        policy_id="01_order_cancellation_policy",
        reason=f"Orders in {status} status cannot be cancelled.",
    )


def check_refund(
    requested_amount: float,
    paid_amount: float,
    payment_status: str,
    recent_claims_count: int = 0,
) -> PolicyDecision:
    """Deterministic rule from Policy 02 (02_refund_and_payment_policy)."""
    settings = get_settings()
    status = payment_status.upper()

    if status == "REFUNDED":
        return PolicyDecision(
            decision="DENY",
            policy_id="02_refund_and_payment_policy",
            reason="This payment has already been refunded.",
        )
    if status != "SUCCESS":
        return PolicyDecision(
            decision="DENY",
            policy_id="02_refund_and_payment_policy",
            reason=f"Refunds are only available for SUCCESS payments (current: {status}).",
        )
    if requested_amount <= 0 or requested_amount > paid_amount:
        return PolicyDecision(
            decision="DENY",
            policy_id="02_refund_and_payment_policy",
            reason=f"Refund amount must be between ₹1 and ₹{paid_amount:.2f}.",
        )
    if recent_claims_count >= 1:
        return PolicyDecision(
            decision="REQUIRE_HUMAN_APPROVAL",
            policy_id="02_refund_and_payment_policy",
            reason=(
                f"Repeat refund claim within {settings.repeat_claim_window_days} days "
                "requires human approval."
            ),
        )
    if requested_amount > settings.auto_refund_max_amount:
        return PolicyDecision(
            decision="REQUIRE_HUMAN_APPROVAL",
            policy_id="02_refund_and_payment_policy",
            reason=(
                f"Refunds above ₹{settings.auto_refund_max_amount:.0f} "
                "require human support approval."
            ),
        )

    return PolicyDecision(
        decision="AUTO_ALLOW",
        policy_id="02_refund_and_payment_policy",
        reason=f"Eligible for automatic refund (≤ ₹{settings.auto_refund_max_amount:.0f}, first claim).",
    )