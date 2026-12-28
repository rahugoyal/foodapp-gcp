from dataclasses import dataclass
from typing import Literal

from app.core.config import get_settings

DecisionType = Literal["AUTO_ALLOW", "REQUIRE_HUMAN_APPROVAL", "DENY"]


@dataclass(frozen=True)
class PolicyDecision:
    decision: DecisionType
    policy_id: str
    reason: str


def check_cancellation(
    order_status: str,
    *,
    minutes_since_confirmed: float | None = None,
    rider_paused_minutes: float | None = None,
) -> PolicyDecision:
    """Deterministic rule from Policy 01 (01_order_cancellation_policy) & Policy 07."""
    status = order_status.upper()

    if status == "PLACED":
        return PolicyDecision(
            decision="AUTO_ALLOW",
            policy_id="01_order_cancellation_policy",
            reason="Orders in PLACED status can be cancelled for free (₹0 fee) with a 100% refund.",
        )
    if status == "CONFIRMED":
        fee_note = (
            "₹0 fee (within 2 minutes of confirmation)"
            if minutes_since_confirmed is not None and minutes_since_confirmed <= 2
            else "fee up to 50% after 2 minutes (₹0 if within 2 minutes)"
        )
        return PolicyDecision(
            decision="REQUIRE_HUMAN_APPROVAL",
            policy_id="01_order_cancellation_policy",
            reason=f"CONFIRMED orders require human support approval ({fee_note}).",
        )
    if status == "PREPARING":
        return PolicyDecision(
            decision="REQUIRE_HUMAN_APPROVAL",
            policy_id="01_order_cancellation_policy",
            reason="Orders in PREPARING status require human support review (fee up to 100%).",
        )
    if status == "OUT_FOR_DELIVERY" and rider_paused_minutes is not None and rider_paused_minutes > 30:
        return PolicyDecision(
            decision="REQUIRE_HUMAN_APPROVAL",
            policy_id="07_delivery_partner_code_and_safety",
            reason=(
                f"Rider safety pause exceeded 30 minutes ({rider_paused_minutes:.0f} min) — "
                "eligible for free cancellation via human support review."
            ),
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
    *,
    order_status: str | None = None,
    restaurant_fault: bool = False,
) -> PolicyDecision:
    """Deterministic rule from Policy 02 (02_refund_and_payment_policy) & Policy 06."""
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
    # Conflict Q2 resolved: eligible PLACED cancellations auto-refund regardless of ₹300 cap
    if (order_status or "").upper() == "PLACED":
        return PolicyDecision(
            decision="AUTO_ALLOW",
            policy_id="02_refund_and_payment_policy",
            reason="Eligible PLACED cancellation qualifies for automatic 100% refund regardless of amount.",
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
        if restaurant_fault:
            return PolicyDecision(
                decision="REQUIRE_HUMAN_APPROVAL",
                policy_id="06_restaurant_partner_sla_policy",
                reason=(
                    f"Restaurant-fault refund (eligible 100%) exceeds ₹{settings.auto_refund_max_amount:.0f} "
                    "and requires human support approval."
                ),
            )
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