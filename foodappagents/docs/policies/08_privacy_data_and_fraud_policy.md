---
policy_id: privacy_data_fraud_v1
version: "1.0"
effective_date: "2026-12-26"
owner: FoodApp Legal, Privacy & Risk
---

# Privacy, Data Protection & Fraud Prevention Policy

## 1. Data We Collect & Why
- **Account data**: name, email, phone, saved delivery addresses (authentication & delivery).
- **Order & payment metadata**: items, totals, `card_last4`, transaction status (fulfillment, receipts, refunds).
- **We never store**: full card numbers, CVV, UPI PINs, or plaintext passwords (bcrypt hashed only).

## 2. Customer Privacy Rights
- Customers can request **view, update, or deletion** of their personal data (non-financial records).
- Financial/tax transaction records are retained as required by applicable law even after account deletion.
- Active delivery details (rider phone/location) are masked once the order reaches `DELIVERED` or `CANCELLED`.

## 3. Fraud & Abuse Signals (Flag for Human Review)
- Repeated missing/wrong-item claims (**≥ 2 claims in 7 days**).
- High refund-to-order ratio or mismatched claim amounts.
- Suspected promo abuse across duplicate accounts.
- **Policy**: Flag silently for human risk review — **never accuse** a customer of fraud in chat.

## 4. Account Suspension & Appeals
- Serious abuse, harassment of riders/staff, or payment chargeback fraud may lead to account restriction.
- Customers may request a human review/appeal through Support; AI cannot lift suspensions.
