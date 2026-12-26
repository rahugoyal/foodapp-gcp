---
policy_id: coupons_offers_v1
version: "1.0"
effective_date: "2026-12-26"
owner: FoodApp Growth & Finance
---

# Coupons, Offers & Discounts Policy

## 1. General Rules
- Only **one coupon code** may be applied per order unless explicitly marked stackable.
- Coupons apply to **item subtotal only** — never to delivery fees, platform fees, or taxes unless stated in the offer terms.
- Minimum cart value (MOV) is checked *before* taxes and fees.
- Discounts are capped at the offer's **maximum discount limit** (e.g., *"50% off up to ₹100"*).

## 2. Common Rejection Reasons
- **Minimum order not met**: Cart subtotal is below the coupon's threshold.
- **Expired offer**: Current timestamp is past `valid_until`.
- **Usage limit reached**: Customer already used the coupon (or first-order coupon used on a repeat account).
- **Restaurant/category ineligible**: Offer applies only to selected partners or items.

## 3. Refunds on Discounted Orders
- Refunds are calculated on the **net amount actually paid** after discount — never on the pre-discount menu price.
- If a full cancellation happens for a `PLACED` order, the used coupon quota is restored when eligible.

## 4. Abuse Prevention & AI Rules
- Creating duplicate accounts to reuse first-order offers is prohibited.
- AI must **never** invent, guess, or manually promise a coupon code not returned by the system.
