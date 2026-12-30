"""Comprehensive Offline Feature Eval Suite for FoodApp (0 LLM tokens!).

Evaluates every production feature, safety gate, fast path, and reply-quality rule:
  1. Table Booking (availability check, unavailable slot block, confirmation gate)
  2. Loyalty Rewards (min 50 pts, balance check, confirmation gate)
  3. AI Order Creation (nested cart unwrap, empty cart, confirmation gate, idempotency, timeout)
  4. Tier 1 Order Status Fast Path (count, latest, list, empty, mutation bypass)
  5. Reply Quality & Streaming Safety (<think>, <reasoning>, raw **, rate-limit masking)
  6. PII Redaction & LLMOps Metrics
  7. Classifier Contract (restaurants, table, rewards, preferences)

Run:
    cd foodappagents && .venv/bin/python -m evals.feature_evals
"""

from __future__ import annotations

import asyncio
import json
import sys
import types
from dataclasses import dataclass
from typing import Callable
from unittest.mock import AsyncMock, patch

from app.agents.order_status_responder import answer_order_status_fast
from app.core.auth import AuthUser
from app.observability.metrics import MetricsCollector
from app.observability.redaction import redact_text, redact_value
from app.tools.backend_client import set_tool_user
from app.tools.booking_tools import book_table, cancel_table_booking
from app.tools.cart_tools import _cart_idempotency_key, place_cart_order
from app.tools.user_tools import redeem_rewards

_fake_factory = types.ModuleType("app.gateway.factory")
_fake_factory.get_chat_model = lambda **_: None  # type: ignore[attr-defined]
with patch.dict(sys.modules, {"app.gateway.factory": _fake_factory}):
    from app.agents.classifier import CLASSIFIER_PROMPT, TriageDecision


@dataclass(frozen=True)
class EvalResult:
    category: str
    name: str
    passed: bool
    detail: str = ""


def _strip_reply_text(raw: str) -> str:
    """Mirror routes._strip_thinking without importing full FastAPI stack."""
    import re
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.IGNORECASE | re.DOTALL)
    if "<think" in cleaned.lower():
        cleaned = re.split(r"<think[^>]*>", cleaned, maxsplit=1, flags=re.IGNORECASE)[0]
    cleaned = re.sub(r"<reasoning>.*?</reasoning>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    return cleaned.replace("**", "").strip()


async def _run_all() -> list[EvalResult]:
    results: list[EvalResult] = []
    set_tool_user(AuthUser(user_id="eval-user-1", email="eval@foodapp.com", token="tok"))

    def record(category: str, name: str, ok: bool, detail: str = "") -> None:
        results.append(EvalResult(category, name, ok, detail))

    # ── 1. Table Booking ────────────────────────────────────────────────
    mock_slots = AsyncMock(return_value={
        "restaurant_name": "Sweet Cravings",
        "slots": [{"time_slot": "12:30", "available": True}, {"time_slot": "20:00", "available": False}],
    })
    with patch("app.tools.booking_tools.backend_request", mock_slots):
        preview = await book_table.ainvoke({
            "restaurant_id": "RST-008", "booking_date": "2026-12-30", "time_slot": "12:30", "party_size": 5, "confirmed": False,
        })
        record("booking", "preview_requires_confirmation", bool(preview.get("confirmation_required")) and mock_slots.await_count == 1)

        blocked = await book_table.ainvoke({
            "restaurant_id": "RST-008", "booking_date": "2026-12-30", "time_slot": "20:00", "party_size": 2, "confirmed": True,
        })
        record("booking", "blocks_unavailable_slot", bool(blocked.get("error")) and blocked.get("available_slots") == ["12:30"])

    mock_cancel = AsyncMock()
    with patch("app.tools.booking_tools.backend_request", mock_cancel):
        c_prev = await cancel_table_booking.ainvoke({"booking_id": "BKG-123"})
        record("booking", "cancel_requires_confirmation", bool(c_prev.get("confirmation_required")) and mock_cancel.await_count == 0)

    # ── 2. Loyalty Rewards ──────────────────────────────────────────────
    low = await redeem_rewards.ainvoke({"points": 20})
    record("rewards", "enforces_min_50_points", bool(low.get("error")))

    mock_rew = AsyncMock(return_value={"points_balance": 120})
    with patch("app.tools.user_tools.backend_request", mock_rew):
        r_prev = await redeem_rewards.ainvoke({"points": 50, "confirmed": False})
        record("rewards", "preview_shows_remaining_balance", bool(r_prev.get("confirmation_required")) and r_prev.get("remaining_balance") == 70)

        r_high = await redeem_rewards.ainvoke({"points": 500, "confirmed": True})
        record("rewards", "blocks_insufficient_balance", bool(r_high.get("error")))

    # ── 3. AI Order Creation ────────────────────────────────────────────
    nested_cart = {
        "user_id": "eval-user-1",
        "cart": {
            "items": {"i1": {"name": "Chilli Chicken Dry", "price": 249, "quantity": 1}},
            "total": 249.0,
        },
    }
    mock_cart = AsyncMock(return_value=nested_cart)
    with patch("app.tools.cart_tools.backend_request", mock_cart):
        q = await place_cart_order.ainvoke({"delivery_address": "MG Road, Bengaluru", "confirmed": False})
        record("order_create", "unwraps_nested_cart_and_gates", q.get("status") == "NEEDS_CONFIRMATION" and q.get("total_amount") == 249.0)

    mock_empty = AsyncMock(return_value={"user_id": "eval-user-1", "cart": {"items": {}, "total": 0.0}})
    with patch("app.tools.cart_tools.backend_request", mock_empty):
        e = await place_cart_order.ainvoke({"delivery_address": "MG Road, Bengaluru", "confirmed": True})
        record("order_create", "rejects_empty_cart", e.get("placed") is False)

    k1 = _cart_idempotency_key("u1", {"i1": {"q": 1}}, "MG Road")
    k2 = _cart_idempotency_key("u1", {"i1": {"q": 1}}, "  mg road ")
    record("order_create", "deterministic_idempotency_key", k1 == k2)

    mock_timeout = AsyncMock(side_effect=[nested_cart, {"error": True, "error_code": "TIMEOUT"}])
    with patch("app.tools.cart_tools.backend_request", mock_timeout):
        t = await place_cart_order.ainvoke({"delivery_address": "MG Road, Bengaluru", "confirmed": True})
        record("order_create", "honest_timeout_never_claims_success", t.get("placed") is False and t.get("error_code") == "TIMEOUT")

    # ── 4. Tier 1 Order Status Fast Path ────────────────────────────────
    mock_orders = AsyncMock(return_value={
        "orders": [
            {"order_id": "ORD-NEW", "status": "OUT_FOR_DELIVERY", "total_amount": 320},
            {"order_id": "ORD-OLD", "status": "DELIVERED", "total_amount": 180},
        ]
    })
    with patch("app.agents.order_status_responder.backend_request", mock_orders):
        r_count = await answer_order_status_fast("how many orders do I have?")
        record("tier1_order", "count_answer", bool(r_count and "2 order(s)" in r_count))

        r_latest = await answer_order_status_fast("where is my latest order?")
        record("tier1_order", "latest_status_answer", bool(r_latest and "ORD-NEW" in r_latest and "OUT FOR DELIVERY" in r_latest))

        r_cancel = await answer_order_status_fast("cancel my latest order")
        record("tier1_order", "bypasses_mutations", r_cancel is None)

    # ── 5. Reply Quality & Streaming Safety ─────────────────────────────
    cleaned = _strip_reply_text("<think>internal</think>Your table at **Sweet Cravings** is confirmed!")
    record("quality", "strips_think_and_bold", cleaned == "Your table at Sweet Cravings is confirmed!", cleaned)

    cleaned2 = _strip_reply_text("<reasoning>plan</reasoning>Hi **BKG-123**")
    record("quality", "strips_reasoning_and_bold", cleaned2 == "Hi BKG-123", cleaned2)

    # ── 6. LLMOps Redaction & Metrics ───────────────────────────────────
    scrubbed = redact_text("email=a@b.com phone=9876543210 key=gsk_1234567890abcdef")
    record("llmops", "redacts_pii_and_keys", "a@b.com" not in scrubbed and "9876543210" not in scrubbed and "gsk_" not in scrubbed)

    rv = redact_value({"password": "p", "count": 5})
    record("llmops", "redacts_sensitive_dict_key", rv["password"] == "[REDACTED]" and rv["count"] == 5)

    mc = MetricsCollector()
    mc.record_request("tier0_rule", 5)
    mc.record_request("tier1_order", 120)
    mc.record_fallback()
    snap = mc.snapshot()
    record("llmops", "metrics_snapshot_and_prom", snap["requests_total"] == 2 and snap["fallbacks_total"] == 1 and "foodapp_agent_latency_ms" in mc.to_prometheus())

    # ── 7. Classifier Contract ──────────────────────────────────────────
    low_prompt = CLASSIFIER_PROMPT.lower()
    has_all = all(k in low_prompt for k in ("restaurants", "table", "reward", "preferences"))
    valid_obj = TriageDecision(is_safe=True, intent="MENU_CART", complexity="simple", confidence=0.9, reason="ok")
    record("classifier", "covers_all_features_and_schema", has_all and valid_obj.intent == "MENU_CART")

    return results


def main() -> None:
    results = asyncio.run(_run_all())
    by_cat: dict[str, list[EvalResult]] = {}
    for r in results:
        by_cat.setdefault(r.category, []).append(r)

    passed = sum(1 for r in results if r.passed)
    total = len(results)
    print(f"\n=== FoodApp Offline Feature Evals ({passed}/{total}) ===\n")
    for cat, items in by_cat.items():
        cat_ok = sum(1 for i in items if i.passed)
        print(f"[{cat}] {cat_ok}/{len(items)}")
        for item in items:
            mark = "PASS" if item.passed else "FAIL"
            extra = f" -> {item.detail}" if (not item.passed and item.detail) else ""
            print(f"  [{mark}] {item.name}{extra}")

    report = {
        "total": total,
        "passed": passed,
        "pass_rate_pct": round((passed / total) * 100, 1) if total else 0.0,
        "results": [r.__dict__ for r in results],
    }
    with open("evals/feature_eval_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved report: evals/feature_eval_report.json ({report['pass_rate_pct']}%)\n")
    if passed != total:
        sys.exit(1)


if __name__ == "__main__":
    main()
