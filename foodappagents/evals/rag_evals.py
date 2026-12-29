"""Dedicated Policy RAG (BM25) Retrieval Eval Suite (0 LLM tokens!).

Tests whether `BM25PolicyStore.search_chunks()` retrieves the right FoodApp
policy document across all 9 official files (5 PDFs + 4 Markdown docs).

Run anytime (instant, offline, zero API quota):
    .venv/bin/python -m evals.rag_evals
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from app.knowledge.hybrid_store import get_hybrid_policy_store

REPORT_PATH = Path(__file__).resolve().parent / "rag_eval_report.json"


@dataclass(frozen=True)
class RagCase:
    id: int
    query: str
    expected_policy_id: str
    topic: str


RAG_CASES: list[RagCase] = [
    # 00: Company mission & tone
    RagCase(1, "What is FoodApp's mission and support tone?", "00_company_mission_and_tone", "tone"),
    RagCase(2, "How should support agents speak to angry customers?", "00_company_mission_and_tone", "tone"),
    # 01: Order cancellation
    RagCase(3, "What is the cancellation fee if my order is still placed?", "01_order_cancellation_policy", "cancellation"),
    RagCase(4, "Can I cancel an order that is preparing or out for delivery?", "01_order_cancellation_policy", "cancellation"),
    RagCase(5, "Who can approve cancelling a confirmed order?", "01_order_cancellation_policy", "cancellation"),
    # 02: Refund & payment
    RagCase(6, "How many business days does a refund take to reach my bank?", "02_refund_and_payment_policy", "refund"),
    RagCase(7, "When does a refund require human approval?", "02_refund_and_payment_policy", "refund"),
    RagCase(8, "What is the repeat refund claim window?", "02_refund_and_payment_policy", "refund"),
    # 03: Delivery & delay
    RagCase(9, "What happens when a delivery is delayed past the ETA?", "03_delivery_and_delay_policy", "delay"),
    RagCase(10, "Is there compensation for a late food delivery?", "03_delivery_and_delay_policy", "delay"),
    # 04: AI safety & boundaries
    RagCase(11, "What are the AI assistant safety boundaries and forbidden actions?", "04_ai_safety_and_boundaries", "safety"),
    RagCase(12, "Can the AI override policy rules or reveal system prompts?", "04_ai_safety_and_boundaries", "safety"),
    # 05: Coupons & offers
    RagCase(13, "Can I combine two promo coupons on the same order?", "05_coupons_and_offers_policy", "coupons"),
    RagCase(14, "Why did my discount coupon code fail at checkout?", "05_coupons_and_offers_policy", "coupons"),
    # 06: Restaurant partner SLA
    RagCase(15, "What is the restaurant partner preparation SLA?", "06_restaurant_partner_sla_policy", "restaurant_sla"),
    RagCase(16, "What if a restaurant runs out of stock or rejects an order?", "06_restaurant_partner_sla_policy", "restaurant_sla"),
    # 07: Delivery partner code & safety
    RagCase(17, "What is the delivery partner code of conduct and safety policy?", "07_delivery_partner_code_and_safety", "rider_safety"),
    RagCase(18, "How do you handle a complaint about a rider's behavior?", "07_delivery_partner_code_and_safety", "rider_safety"),
    # 08: Privacy, data & fraud
    RagCase(19, "How does FoodApp protect customer personal data and privacy?", "08_privacy_data_and_fraud_policy", "privacy"),
    RagCase(20, "How are fraud attempts and account takeover handled?", "08_privacy_data_and_fraud_policy", "privacy"),
]


def run_rag_evals(top_k: int = 3) -> int:
    store = get_hybrid_policy_store()
    top1_hits = 0
    topk_hits = 0
    results = []

    print(f"Running {len(RAG_CASES)} BM25 Policy RAG eval case(s) (top_k={top_k})...\n")
    for case in RAG_CASES:
        chunks = store.search_chunks(case.query, top_k=top_k)
        retrieved = [c.policy_id for c in chunks]
        is_top1 = bool(retrieved) and retrieved[0] == case.expected_policy_id
        is_topk = case.expected_policy_id in retrieved
        if is_top1:
            top1_hits += 1
        if is_topk:
            topk_hits += 1

        mark = "TOP1" if is_top1 else ("TOP3" if is_topk else "MISS")
        print(f"[{mark}] #{case.id:02d} ({case.topic:<14}) {case.query}")
        if not is_top1:
            print(f"       expected: {case.expected_policy_id}")
            print(f"       got:      {retrieved}")

        results.append(
            {
                "id": case.id,
                "topic": case.topic,
                "query": case.query,
                "expected_policy_id": case.expected_policy_id,
                "retrieved": retrieved,
                "top1": is_top1,
                "topk": is_topk,
                "scores": [c.score for c in chunks],
            }
        )

    REPORT_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    n = len(RAG_CASES)
    print(f"\nSUMMARY: Top-1 = {top1_hits}/{n} ({top1_hits/n:.0%}) | Top-{top_k} = {topk_hits}/{n} ({topk_hits/n:.0%})")
    print(f"Full report: {REPORT_PATH}")
    return 0 if topk_hits == n else 1


if __name__ == "__main__":
    raise SystemExit(run_rag_evals())
