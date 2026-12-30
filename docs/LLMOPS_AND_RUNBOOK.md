# FoodApp — LLMOps & Production Runbook

Reference guide for operating, evaluating, monitoring, and safely deploying FoodApp on **Google Cloud Run (`asia-south1`, project `foodapp-519117`)**.

---

## 1. The 6 LLMOps Pillars in FoodApp

| # | Pillar | Problem Solved | Implementation |
|---|---|---|---|
| **1** | **Versioning** | Know *which* prompt/model caused a behavior shift | `PROMPT_VERSION` (`v1.3`), `POLICY_VERSION` (`v1.0`), `primary_model`, `fast_model` in `app/observability/metrics.py` |
| **2** | **Safety & Privacy** | Block prompt injections & stop PII/secret leaks | `app/guardrails/input_guard.py`, `app/observability/redaction.py`, `app/core/logging.py` (`severity` + redaction) |
| **3** | **Automated Evals & CI** | Catch regressions *before* merge | `.github/workflows/ci.yml` + `foodappagents/evals/` |
| **4** | **Observability** | Live errors, `p50/p95/p99` latency, silent fallbacks | `/agent/metrics`, `/metrics`, LiteLLM fallback hook (`llm_fallback_used`), GCP Dashboard + 4 log-based metrics |
| **5** | **Cost & Latency Control** | Avoid 5-hop LLM calls on simple/repeated queries | Tier 0 rule router, FAQ cache, Tier 1 `order_status_responder.py`, pooled `httpx.AsyncClient` |
| **6** | **Deployment Safety** | Safe rollouts & instant rollback | Cloud Run revision traffic splitting (`--to-revisions`) |

---

## 2. Evaluation Suites & Baseline Scores

Run from `foodappagents/`:

```bash
# Offline / 0 LLM tokens (safe to run anytime)
.venv/bin/python -m evals.feature_evals          # 19/19 (100.0%)
.venv/bin/python -m evals.golden_evals           # 30/30 (100.0%) — curated E001-E500
.venv/bin/python -m evals.rag_evals              # Top-1: 16/20 (80%) | Top-3: 20/20 (100%)
.venv/bin/python -m evals.policy_evals --mode retrieval  # Top-1: 82/100 | Top-3: 92/100

# Live LLM evals (uses Groq / Gemini quota)
.venv/bin/python -m evals.run_evals              # 11/11 (100.0%)
.venv/bin/python -m evals.order_evals --all      # 96/100 → re-ran 4 fails: 4/4
.venv/bin/python -m evals.payment_evals --all    # 87/100 → v1.3: 98/100
```

Offline unit tests:

```bash
# Backend (12 tests)
foodappbackend/.venv/bin/python -m unittest discover -s foodappbackend/tests -p "test_*.py" -v

# Agents (18+ tests)
cd foodappagents && .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v

# Android JVM unit tests + Compose UI test compile
cd foodappfrontend && ./gradlew testDebugUnitTest compileDebugAndroidTestKotlin
```

---

## 3. GCP Monitoring, Logging & Budget Links

- **Custom Dashboard (`FoodApp LLMOps & Reliability`)**:
  `https://console.cloud.google.com/monitoring/dashboards/custom/c2b6e36d-6f8b-4694-bfb5-5f81ca48eed1?project=foodapp-519117`
  *(Version-controlled config: `infra/monitoring/foodapp-llmops-dashboard.json`)*
- **Cloud Logging Query Explorer**:
  `https://console.cloud.google.com/logs/query?project=foodapp-519117`
- **Billing Budget Guardrail (`₹200 INR/mo` at 50% / 90% / 100%)**:
  `https://console.cloud.google.com/billing/01D12D-3D91AA-17D65F/budgets`

### 4 Log-Based Metrics Created in GCP
1. `foodapp_llm_fallbacks` — `jsonPayload.message="llm_fallback_used"`
2. `foodapp_agent_errors` — `severity>=ERROR` on `foodapp-support-agent`
3. `foodapp_guardrail_blocks` — `input_guard_blocked` or `classifier_blocked`
4. `foodapp_fast_path_hits` — `fast_route_completed`, `faq_cache_completed`, or `tier1_faq_completed`

### Useful Cloud Logging Queries
```text
# Errors only
resource.type="cloud_run_revision"
resource.labels.service_name="foodapp-support-agent"
severity>=ERROR

# Latency by route
resource.type="cloud_run_revision"
resource.labels.service_name="foodapp-support-agent"
jsonPayload.latency_ms:*

# Trace a single request
resource.type="cloud_run_revision"
resource.labels.service_name="foodapp-support-agent"
jsonPayload.trace_id="PASTE_TRACE_ID"

# Rate limits / fallbacks
resource.type="cloud_run_revision"
resource.labels.service_name="foodapp-support-agent"
("RateLimitError" OR "429 Too Many Requests" OR "llm_fallback_used")
```

---

## 4. Canary Rollout & Instant Rollback (Cloud Run)

```bash
# 1. List recent revisions
gcloud run revisions list --service=foodapp-support-agent \
  --region=asia-south1 --project=foodapp-519117 --limit=5

# 2. Canary: 10% NEW, 90% OLD
gcloud run services update-traffic foodapp-support-agent \
  --region=asia-south1 --project=foodapp-519117 \
  --to-revisions=NEW_REVISION=10,OLD_REVISION=90

# 3a. Promote when dashboard looks healthy
gcloud run services update-traffic foodapp-support-agent \
  --region=asia-south1 --project=foodapp-519117 \
  --to-revisions=NEW_REVISION=100

# 3b. Instant rollback (~2 seconds, no rebuild)
gcloud run services update-traffic foodapp-support-agent \
  --region=asia-south1 --project=foodapp-519117 \
  --to-revisions=OLD_REVISION=100
```

---

## 5. Free-Tier Cost Profile & Operations Tips

- **Cloud Run**: All 12 services use `minScale=0`, `maxScale=1`, and request-based billing (`cpu-throttling=true`) → **$0 when idle**.
- **Cross-Encoder Reranker**: Controlled via `ENABLE_CROSS_ENCODER=true|false` on `foodapp-support-agent` (cached with `@lru_cache(maxsize=1)` inside `1Gi` RAM).
- **Pub/Sub Push Notifications**: `order-notifications-push-sub` uses HTTP push to `notification-service/pubsub/push` so Cloud Run wakes automatically from `minScale=0`.
- **Promote User Roles in Neon Postgres**:
  ```sql
  UPDATE users SET role = 'support_admin'    WHERE email = 'admin@email.com';
  UPDATE users SET role = 'delivery_partner' WHERE email = 'delivery@email.com';
  ```
  Users must log out and back in to receive fresh JWTs with the updated `role` claim.
- **Common Troubleshooting**:
  - Slow AI responses (15–35s): check Groq `429 RPD/TPM` logs — daily free-tier caps trigger fallback to `gemini/gemini-3.5-flash-lite`.
  - Cold-start `requests_total: 0` on `/agent/metrics`: expected after scale-to-zero; rely on Cloud Logging log-based metrics for durable history.
  - Cloud Run deploy quota error (`Quota exceeded for total allowable CPU`): transient parallel rollout spike; re-run only the failed job.
