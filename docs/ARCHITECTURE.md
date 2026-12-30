# FoodApp — System Architecture

Production-grade, cloud-native food ordering platform deployed on **Google Cloud Run (`asia-south1`, project `foodapp-519117`)** with **Neon Postgres (`pgvector`)**, **Upstash Redis**, **GCP Pub/Sub**, **Firebase Cloud Messaging (FCM)**, and a **multi-agent AI support platform**.

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Android App (Kotlin + Jetpack Compose + Hilt)"]
        C[Customer Workspace]
        D[Delivery Partner Workspace]
        A[Support Admin Workspace]
        FCM_C[Firebase Messaging Service]
    end

    subgraph GCP["Google Cloud Run (asia-south1, minScale=0, maxScale=1)"]
        GW["nginx-gateway<br/>(auth_request, RBAC headers, X-Request-ID, rate limits)"]

        subgraph Backend["8 Backend Microservices (FastAPI)"]
            US["user-service<br/>Auth/JWT/RBAC, Profile,<br/>Preferences, Rewards, FCM"]
            MS["menu-service<br/>Categories, Items, Restaurants,<br/>Table Bookings (Redis Lock)"]
            CS["cart-service<br/>Redis Cart CRUD"]
            OS["order-service<br/>Orders, Idempotency,<br/>State Machine"]
            PS["payment-service<br/>Payments & Idempotent Refunds"]
            DS["delivery-service<br/>Assignment & Tracking"]
            WS["websocket-service<br/>Live Order Updates"]
            NS["notification-service<br/>POST /pubsub/push → FCM"]
        end

        subgraph AI["AI Support Platform (3 Services)"]
            SA["foodapp-support-agent<br/>DeepAgents + LiteLLM + Hybrid RAG<br/>+ /admin + /agent/metrics + /metrics"]
            MCP["foodapp-menu-mcp<br/>Streamable HTTP MCP<br/>(Menu, Restaurants, Table Slots)"]
            A2A["foodapp-restaurant-a2a<br/>A2A v1 Kitchen Agent"]
        end

        PSUB[("GCP Pub/Sub<br/>topic: order-notifications")]
        OBS["Cloud Logging + Monitoring<br/>(4 Log-Based Metrics + Dashboard)"]
    end

    subgraph Data["Managed Data & LLM Providers"]
        NEON[("Neon Postgres + pgvector<br/>Users, Orders, Payments, Bookings,<br/>Checkpoints, Approvals, Policy Vectors")]
        REDIS[("Upstash Redis<br/>Sessions, Carts, Booking Locks,<br/>Chat History, FAQ Cache")]
        LLM["LiteLLM Gateway<br/>Groq gpt-oss-120b / gpt-oss-20b / qwen3.8-27b<br/>→ Fallback: Gemini 3.5 Flash-Lite"]
        FCM["Firebase Cloud Messaging"]
    end

    C & D & A -->|HTTPS + JWT| GW
    C -->|SSE Stream| SA
    C <-->|WebSocket| WS

    GW --> US & MS & CS & OS & PS & DS
    SA -->|MCP HTTP| MCP
    SA -->|A2A HTTP| A2A
    SA -->|Pooled HTTPS + JWT| GW
    MCP -->|Pooled HTTPS| GW

    US & MS & OS & PS & DS --> NEON
    US & MS & CS & OS --> REDIS
    SA --> NEON & REDIS & LLM

    OS & PS & DS -->|Publish| PSUB
    PSUB -->|Pull| WS
    PSUB -->|HTTP Push| NS
    NS --> NEON
    NS --> FCM --> FCM_C

    SA & Backend -.->|Structured PII-Redacted JSON| OBS
```

---

## 2. AI Support Agent Request Flow (Tiered Routing)

```mermaid
flowchart TD
    Q["User Message (POST /agent/chat/stream)"] --> G1["Layer 1: Regex Input Guard<br/>(English / Typos / Hinglish — 0 tokens)"]
    G1 -->|Blocked| B1["Reply: Policy Block (blocked_input_guard)"]
    G1 -->|Allowed| T0{"Tier 0: Rule-Based Router<br/>(Greetings / Show My Cart — 0 tokens)"}
    T0 -->|Matched| R0["Instant Reply (~5–200ms)"]
    T0 -->|Miss| FC{"Public FAQ Exact/Semantic Cache<br/>(0 tokens)"}
    FC -->|Hit| RF["Cached Policy Reply (~20ms)"]
    FC -->|Miss| CL["Layer 2: Fast Classifier<br/>(Safety + Intent + Complexity)"]

    CL -->|UNSAFE| B2["Reply: Blocked (blocked_classifier)"]
    CL -->|OUT_OF_SCOPE| B3["Reply: Support Scope Only"]
    CL -->|POLICY_FAQ| T1F["Tier 1: Hybrid RAG + 1 LLM Call<br/>(BM25 + pgvector + RRF + Cross-Encoder)"]
    CL -->|ORDER_DELIVERY simple| T1O["Tier 1: Direct Backend Lookup<br/>(0 LLM hops, ~200–400ms)"]
    CL -->|CONVERSATION simple| T1C["Tier 1: Fast Model Follow-up"]
    CL -->|Complex / Write Action| T2["Tier 2: DeepAgents Supervisor"]

    T2 --> S1["order-specialist<br/>(Orders, Tracking, Cancel, A2A)"]
    T2 --> S2["payment-specialist<br/>(Payments, Policy-Gated Refunds)"]
    T2 --> S3["policy-specialist<br/>(Hybrid RAG + Citations)"]
    T2 --> S4["menu-cart-specialist<br/>(Restaurants, Menu, Bookings,<br/>Cart, Checkout, Preferences, Rewards)"]

    S1 & S2 -->|Policy REQUIRE_HUMAN_APPROVAL| HITL["LangGraph interrupt()<br/>→ Saved in Neon Postgres<br/>→ Admin Approves via JWT"]
    S4 -->|Write Action| CONF["Confirmation Gate<br/>(confirmed=False Preview First)"]
    T2 --> OUT["Stream Clean Answer<br/>(No think/reasoning tags, no **, no trace SSE)"]
```

---

## 3. Order Lifecycle & Real-Time Notifications

```mermaid
sequenceDiagram
    actor Customer
    participant App as Android App
    participant GW as nginx-gateway
    participant OS as order-service
    participant PSUB as GCP Pub/Sub
    participant NS as notification-service
    participant WS as websocket-service
    actor Admin as Admin / Delivery

    Customer->>App: Tap "Proceed to Pay" → "Confirm & Pay"
    App->>GW: POST /api/orders/place (JWT + X-Idempotency-Key)
    GW->>OS: Forward + X-User-ID + X-User-Role
    OS->>OS: Save Order (PLACED) + Clear Redis Cart
    OS-->>PSUB: Publish {order_id, user_id, status: PLACED}
    App-->>Customer: Stay on "Order Confirmed!" (Track Order Live button)

    par Real-Time Fan-Out
        PSUB->>WS: Pull event → Live Tracking Stepper
    and Lock-Screen Push (Wakes minScale=0)
        PSUB->>NS: POST /pubsub/push
        NS->>NS: Lookup fcm_token in Neon Postgres
        NS->>Customer: FCM Android Tray Notification
    end

    Admin->>GW: PUT /api/orders/status (CONFIRMED → PREPARING → OUT_FOR_DELIVERY → DELIVERED)
    GW->>OS: Enforce RBAC + State Machine
    OS-->>PSUB: Publish status update → WS + FCM
```

---

## 4. Security & RBAC Model

| Role | Capabilities |
|---|---|
| `customer` *(default)* | Own cart, orders (place / cancel own), payments, table bookings, preferences, rewards, AI chat |
| `delivery_partner` | `GET /orders/all`, update orders to `OUT_FOR_DELIVERY` / `DELIVERED`, delivery tracking routes |
| `support_admin` | `GET /orders/all`, full order state transitions, HITL refund/cancellation approvals (`/agent/approvals`) |

- **Nginx Gateway** verifies JWT via `user-service /auth/verify` and injects trusted `X-User-ID`, `X-User-Email`, and `X-User-Role` headers on all protected routes (including `/api/menu/bookings`, while keeping `/api/menu/bookings/slots` public for MCP).
- **Idempotency**: Server-side unique keys in Neon Postgres for `POST /orders/place` and `POST /payments/refund/{id}`.
- **Concurrency Safety**: Redis `SET NX EX` distributed lock prevents double-booking the same restaurant time slot.
- **PII Protection**: Structured JSON logs scrub emails, Indian phone numbers, card numbers, Bearer JWTs, API keys, OTPs, CVVs, and sensitive dict keys before stdout.

---

## 5. CI/CD Pipeline

| Workflow | Trigger | Purpose |
|---|---|---|
| `.github/workflows/ci.yml` | PRs & pushes to `main` | Offline backend tests (`12`), offline agent tests (`18+`), Android unit tests + debug APK, Docker build validation |
| `.github/workflows/deploy.yml` | Merges to `main`, tags | Change-only Artifact Registry build + Cloud Run deploy (preserves existing env vars/secrets) |
| `.github/workflows/publish-artifacts.yml` | Merges & `v*.*.*` tags | GHCR images + versioned Android APK release (`foodapp-vX.Y.Z-debug.apk`) |

---

## 6. Service Endpoints (`asia-south1`, `foodapp-519117`)

| Service | URL |
|---|---|
| `nginx-gateway` | `https://nginx-gateway-68376766758.asia-south1.run.app` |
| `foodapp-support-agent` | `https://foodapp-support-agent-68376766758.asia-south1.run.app` |
| Admin Approvals UI | `https://foodapp-support-agent-68376766758.asia-south1.run.app/admin` |
| LLMOps Metrics (JSON / Prom) | `/agent/metrics` and `/metrics` |
| `foodapp-menu-mcp` | `https://foodapp-menu-mcp-68376766758.asia-south1.run.app/mcp` |
| `foodapp-restaurant-a2a` | `https://foodapp-restaurant-a2a-68376766758.asia-south1.run.app/.well-known/agent-card.json` |
| `notification-service` | `https://notification-service-68376766758.asia-south1.run.app/pubsub/push` |
| `websocket-service` | `wss://websocket-service-68376766758.asia-south1.run.app/ws/{user_id}` |
