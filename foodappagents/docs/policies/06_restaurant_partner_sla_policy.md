---
policy_id: restaurant_partner_sla_v1
version: "1.0"
effective_date: "2026-12-26"
owner: FoodApp Partner Operations
---

# Restaurant Partner SLA & Food Safety Policy

## 1. Order Acceptance & Preparation
- Restaurants must **accept or reject** incoming orders within **2 minutes**.
- Unaccepted orders auto-cancel with a **100% refund** to the customer.
- Preparation must stay within the item's published `prep_time` (+5 min buffer).

## 2. Out-of-Stock & Substitutions
- Restaurants must mark unavailable dishes as `is_available = false` immediately.
- Substitutions are **not allowed** without explicit customer confirmation.
- Partial unavailable items → refund the unavailable item value automatically if **≤ ₹300** (1st claim in 7 days), or pause for **human support approval** if **> ₹300** (or cancel full order if customer chooses).

## 3. Packaging & Food Quality Standards
- Liquids and hot items must be sealed and spill-proof.
- Tamper-evident seals are mandatory on all delivery bags.
- **Veg / Non-Veg separation**: Mixing vegetarian and non-vegetarian items or sending non-veg for a veg order is a **Severity-1 complaint** — eligible for a full refund (**human approval required if > ₹300**) + immediate escalation to Partner Quality team.

## 4. Food Safety Incidents (P0 Escalation)
Reports of foreign objects, spoiled food, allergic reactions, or food poisoning:
- Express immediate concern and advise seeking medical help if unwell.
- **Immediately escalate to human P0 safety queue** — never close automatically.
- Preserve `order_id`, item names, and timestamp for investigation.
