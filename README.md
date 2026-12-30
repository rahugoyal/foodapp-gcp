# FoodApp — Cloud-Native Microservices & AI Support Platform

A Swiggy/Zomato-style food ordering platform deployed on **Google Cloud Run (`asia-south1`)** with **Neon Postgres**, **Upstash Redis**, a **multi-agent AI support platform**, and a **Kotlin / Jetpack Compose Android app**.

---

## App Screenshots

### Core Ordering Flow
<table>
  <tr>
    <td align="center"><b>Login</b><br><img src="docs/screenshots/01_login.jpg" width="200" alt="Login"></td>
    <td align="center"><b>Menu (Veg & Sort)</b><br><img src="docs/screenshots/02_menu.jpg" width="200" alt="Menu"></td>
    <td align="center"><b>Cart</b><br><img src="docs/screenshots/03_cart.jpg" width="200" alt="Cart"></td>
    <td align="center"><b>Order Confirmed</b><br><img src="docs/screenshots/04_order_confirmed.jpg" width="200" alt="Order Confirmed"></td>
  </tr>
  <tr>
    <td align="center"><b>Live Tracking (WebSocket)</b><br><img src="docs/screenshots/05_live_tracking.jpg" width="200" alt="Live Order Tracking"></td>
    <td align="center"><b>Orders & Table Bookings</b><br><img src="docs/screenshots/06_orders_and_bookings.jpg" width="200" alt="Orders and Table Bookings"></td>
    <td align="center"><b>Rewards & Loyalty</b><br><img src="docs/screenshots/07_rewards.jpg" width="200" alt="Rewards and Loyalty"></td>
    <td align="center"><b>Profile (Role Workspaces)</b><br><img src="docs/screenshots/08_profile.jpg" width="200" alt="Profile"></td>
  </tr>
</table>

### AI Support Assistant (Multi-Agent + MCP + RAG)
<table>
  <tr>
    <td align="center"><b>Orders, Refunds & Discovery</b><br><img src="docs/screenshots/09_ai_chat_orders_restaurants.jpg" width="220" alt="AI Chat Orders and Restaurants"></td>
    <td align="center"><b>Live Table Booking</b><br><img src="docs/screenshots/10_ai_chat_table_booking.jpg" width="220" alt="AI Chat Table Booking"></td>
    <td align="center"><b>Restaurant Menu & Cart</b><br><img src="docs/screenshots/11_ai_chat_menu_cart.jpg" width="220" alt="AI Chat Menu and Cart"></td>
  </tr>
</table>

---

## Architecture

- **[Full System Architecture & Diagrams](docs/ARCHITECTURE.md)** — Mermaid diagrams for microservices, multi-agent tiered routing, order lifecycle, RBAC, and CI/CD.
- **[LLMOps & Production Runbook](docs/LLMOPS_AND_RUNBOOK.md)** — 6 LLMOps pillars, eval scoreboard, GCP Monitoring queries, canary rollout/rollback, and troubleshooting.

| Layer | Folder | Stack | Services |
| --- | --- | --- | --- |
| **Backend API** | `foodappbackend/` | FastAPI, SQLAlchemy, Redis, Nginx | `nginx-gateway`, `user`, `menu`, `cart`, `order`, `payment`, `delivery`, `websocket`, `notification` |
| **AI Platform** | `foodappagents/` | DeepAgents, LiteLLM, Hybrid RAG (BM25 + FastEmbed RRF), MCP, A2A | `foodapp-support-agent` (+ `/admin`), `foodapp-menu-mcp`, `foodapp-restaurant-a2a` |
| **Mobile App** | `foodappfrontend/` | Kotlin, Jetpack Compose, Hilt, Retrofit, OkHttp SSE | Android client (`minSdk 31`, `compileSdk 36`) |

### Key AI Features
- **Tiered Intelligent Routing**: Tier 0 rule-based fast path (greetings, orders, cart — 0 LLM tokens) → Tier 1 FAQ cache / fast responder → DeepAgents supervisor with 4 specialists.
- **LiteLLM Multi-Model Gateway**: Primary `groq/openai/gpt-oss-120b` with automatic fallbacks (`gpt-oss-20b`, `qwen3.8-27b`).
- **LangChain Hybrid RAG**: `MarkdownHeaderTextSplitter` + `RecursiveCharacterTextSplitter` + `BM25Retriever` + `InMemoryVectorStore` (`BAAI/bge-small-en-v1.5`) fused with `EnsembleRetriever` (RRF).
- **Policy-First HITL & Safety**: Input guardrails, policy gates for cancellations/refunds, idempotency keys, 7-day repeat refund claim tracking, and live admin approvals (`/admin`).
- **Standards-Based Integrations**: Streamable HTTP MCP server (`foodapp-menu-mcp`) and official `a2a-sdk` Restaurant Agent (`foodapp-restaurant-a2a`).

---

## Live Cloud Run Endpoints (`asia-south1`, `foodapp-519117`)

- **API Gateway**: `https://nginx-gateway-68376766758.asia-south1.run.app`
- **AI Support Agent**: `https://foodapp-support-agent-68376766758.asia-south1.run.app`
- **Admin Approvals Dashboard**: `https://foodapp-support-agent-68376766758.asia-south1.run.app/admin`
- **WebSocket Service**: `wss://websocket-service-68376766758.asia-south1.run.app/ws/{user_id}`
- **Menu MCP Server**: `https://foodapp-menu-mcp-68376766758.asia-south1.run.app/mcp`
- **Restaurant A2A Agent**: `https://foodapp-restaurant-a2a-68376766758.asia-south1.run.app/.well-known/agent-card.json`

---

## CI/CD & Versioning

| Workflow | Trigger | What It Does |
| --- | --- | --- |
| [ci.yml](.github/workflows/ci.yml) | Pull requests & pushes to `main` | Python syntax/AST checks, Android unit tests + debug APK artifact, Docker build validation for all 12 services |
| [publish-artifacts.yml](.github/workflows/publish-artifacts.yml) | Merges to `main` & `v*.*.*` tags | Pushes all 12 Docker images to **GHCR** (`latest`, `sha-<short>`, and `vX.Y.Z` on tags); publishes versioned APK + auto-generated release notes on `v*.*.*` tags |
| [deploy.yml](.github/workflows/deploy.yml) | Merges to `main`, `v*.*.*` tags & manual | Builds & pushes all 12 images to **Artifact Registry** and deploys directly to **Cloud Run** (preserving existing env vars/secrets). Enabled via GitHub variable `ENABLE_CLOUD_RUN_DEPLOY=true` + secret `GCP_SA_KEY`. |

### Creating a Proper Versioned Release
```bash
git checkout main && git pull
git tag -a v1.0.0 -m "v1.0.0: Cloud Run migration, AI support platform, CI/CD"
git push origin v1.0.0
```
GitHub Actions automatically:
1. Generates structured **Release Notes** listing every merged PR since the previous tag.
2. Attaches **`foodapp-v1.0.0-debug.apk`** to the release for direct phone install.
3. Tags all 12 GHCR images with **`:v1.0.0`** (plus `:latest` and `:sha-<short>`).
4. Deploys all 12 services directly to **Cloud Run** (once `ENABLE_CLOUD_RUN_DEPLOY=true` and `GCP_SA_KEY` are set).

---

## Enabling Direct Cloud Run Auto-Deploy

In **GitHub → Settings → Secrets and variables → Actions**:
- **Secrets**:
  - `GCP_SA_KEY` — JSON key for a service account with `roles/run.admin`, `roles/artifactregistry.writer`, and `roles/iam.serviceAccountUser`
  - `GCP_PROJECT_ID` — `foodapp-519117`
  - `GCP_REGION` — `asia-south1`
- **Variables**:
  - `ENABLE_CLOUD_RUN_DEPLOY` — `true`

> Existing Cloud Run environment variables and secrets (Neon Postgres, Upstash Redis, Groq API key, JWT secret) are **preserved automatically** on every deploy because `--set-env-vars` is intentionally omitted.

---

## Security Notes
- Never commit `.env` files, API keys, database passwords, or JWT secrets.
- Always run local evals with your own environment variables via `foodappagents/.env` (gitignored).
