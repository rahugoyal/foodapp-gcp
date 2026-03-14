# FoodieApp - Food Delivery Platform

A full-stack food delivery application similar to Swiggy/Zomato, built with Python microservices backend and native Android (Kotlin + Jetpack Compose) frontend.

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    Android App (Kotlin)                       │
│              Jetpack Compose + MVVM + Hilt DI                │
└──────────────────────┬───────────────────────────────────────┘
                       │ HTTP / WebSocket
┌──────────────────────▼───────────────────────────────────────┐
│                    API Gateway (:8000)                        │
│               FastAPI Reverse Proxy + WS Proxy               │
└──┬──────┬──────┬──────┬──────┬──────┬────────────────────────┘
   │      │      │      │      │      │
┌──▼──┐┌──▼──┐┌──▼──┐┌──▼──┐┌──▼──┐┌──▼──┐
│Auth ││Food ││Order││Pay- ││Deli-││Web- │
│Svc  ││Svc  ││Svc  ││ment ││very ││Sock │
│:8001││:8002││:8003││:8004││:8005││:8006│
└──┬──┘└──┬──┘└──┬──┘└──┬──┘└──┬──┘└──┬──┘
   │      │      │      │      │      │
   ▼      ▼      ▼      ▼      ▼      │
┌──────────────────────────────────┐   │
│         PostgreSQL Database      │   │
└──────────────────────────────────┘   │
                                       │
┌──────────────────────────────────────▼──┐
│        Google Cloud Pub/Sub             │
│     (Event-Driven Communication)        │
└─────────────────────────────────────────┘
```

## Tech Stack

### Backend (Python)
- **FastAPI** - High-performance async web framework
- **SQLAlchemy** - ORM for PostgreSQL
- **JWT (PyJWT)** - Token-based authentication
- **Google Cloud Pub/Sub** - Event-driven inter-service messaging
- **WebSocket** - Real-time order tracking
- **Docker** - Containerization
- **GCP Cloud Run** - Serverless container deployment

### Frontend (Android)
- **Kotlin** - Primary language
- **Jetpack Compose** - Modern declarative UI
- **Hilt** - Dependency injection
- **Retrofit + OkHttp** - HTTP networking
- **Coil** - Image loading
- **DataStore** - Token/preference storage
- **Navigation Compose** - Screen navigation
- **MVVM Architecture** - Clean separation of concerns

### Infrastructure
- **Docker & Docker Compose** - Local development
- **GCP Cloud Run** - Production deployment
- **GitHub Actions** - CI/CD pipelines
- **Google Artifact Registry** - Container image storage
- **Google Cloud Pub/Sub** - Event messaging

## Microservices

| Service | Port | Description |
|---------|------|-------------|
| **API Gateway** | 8000 | Routes requests to backend services, WebSocket proxy |
| **Auth Service** | 8001 | User registration, login, JWT token management |
| **Food Service** | 8002 | Food categories, items listing, search, filtering |
| **Order Service** | 8003 | Cart management, order placement, order tracking |
| **Payment Service** | 8004 | Payment initiation, confirmation, transaction management |
| **Delivery Service** | 8005 | Delivery partner registration, assignment, location tracking |
| **WebSocket Service** | 8006 | Real-time order status updates via WebSocket |

## Pub/Sub Events

| Topic | Publisher | Subscribers |
|-------|-----------|-------------|
| `order-created` | Order Service | Payment Service, Delivery Service |
| `order-status-updated` | Order Service | WebSocket Service |
| `payment-completed` | Payment Service | Order Service |
| `payment-failed` | Payment Service | Order Service |
| `delivery-assigned` | Delivery Service | Order Service, WebSocket Service |
| `delivery-status-updated` | Delivery Service | Order Service, WebSocket Service |

## Getting Started

### Prerequisites
- Docker & Docker Compose
- Python 3.11+
- Android Studio (for the Android app)
- JDK 17

### Local Development

1. **Clone the repository**
   ```bash
   git clone https://github.com/your-org/foodie-app.git
   cd foodie-app
   ```

2. **Start all backend services**
   ```bash
   docker-compose up --build
   ```
   This starts PostgreSQL, Pub/Sub Emulator, all microservices, and the API Gateway.

3. **Verify services are running**
   ```bash
   curl http://localhost:8000/health
   curl http://localhost:8000/services
   ```

4. **Open the Android app**
   - Open `android/` folder in Android Studio
   - Build and run on emulator or device
   - The app connects to `http://10.0.2.2:8000` (Android emulator localhost)

### API Endpoints

#### Auth
- `POST /auth/register` - Register new user
- `POST /auth/login` - Login and get JWT token
- `GET /auth/me` - Get current user profile

#### Food
- `GET /food/categories` - List all categories
- `GET /food/items?category_id=1&search=pizza&is_veg=true` - Search food items
- `GET /food/items/{id}` - Get food item details

#### Cart
- `GET /cart` - Get user's cart
- `POST /cart/add` - Add item to cart
- `PUT /cart/{id}` - Update cart item quantity
- `DELETE /cart/{id}` - Remove item from cart

#### Orders
- `POST /orders` - Place order
- `GET /orders` - List user's orders
- `GET /orders/{id}` - Get order details

#### Payments
- `POST /payments/initiate` - Initiate payment
- `POST /payments/confirm` - Confirm payment

#### Delivery
- `POST /delivery/register` - Register as delivery partner
- `PUT /delivery/location` - Update delivery location
- `PUT /delivery/status/{status}` - Update delivery status
- `GET /delivery/tracking/{orderId}` - Get delivery tracking

#### WebSocket
- `ws://localhost:8000/ws/user/{userId}` - User order updates
- `ws://localhost:8000/ws/order/{orderId}` - Order-specific tracking

## GCP Cloud Run Deployment

### Prerequisites
1. GCP Project with billing enabled
2. Enable Cloud Run, Artifact Registry, and Pub/Sub APIs
3. Create Workload Identity Federation for GitHub Actions

### Required GitHub Secrets
| Secret | Description |
|--------|-------------|
| `GCP_PROJECT_ID` | Your GCP project ID |
| `GCP_REGION` | Deployment region (e.g., `us-central1`) |
| `WIF_PROVIDER` | Workload Identity Federation provider |
| `WIF_SERVICE_ACCOUNT` | Service account email |
| `DATABASE_URL` | PostgreSQL connection string |
| `JWT_SECRET_KEY` | JWT signing secret |

### Manual Deployment
```bash
# Authenticate with GCP
gcloud auth login
gcloud config set project YOUR_PROJECT_ID

# Build and push images
for service in auth-service food-service order-service payment-service delivery-service websocket-service gateway; do
  cd backend
  docker build -f $service/Dockerfile -t gcr.io/YOUR_PROJECT_ID/$service .
  docker push gcr.io/YOUR_PROJECT_ID/$service
  gcloud run deploy $service --image gcr.io/YOUR_PROJECT_ID/$service --platform managed --region us-central1 --allow-unauthenticated
  cd ..
done
```

## Android App Features

- **User Authentication** - Register/Login with JWT tokens
- **Food Browsing** - Categories, search, veg/non-veg filter
- **Cart Management** - Add/remove items, adjust quantities
- **Order Placement** - Delivery address, payment method selection
- **Payment Integration** - Card, UPI, Cash payment options
- **Real-Time Tracking** - WebSocket-based order status updates
- **Delivery Partner Dashboard** - Accept orders, update status, location tracking
- **Progress Visualization** - Step-by-step order progress timeline

## Project Structure

```
foodie-app/
├── backend/
│   ├── shared/              # Shared utilities (DB, Auth, Pub/Sub, Schemas)
│   ├── auth-service/        # Authentication microservice
│   ├── food-service/        # Food catalog microservice
│   ├── order-service/       # Order management microservice
│   ├── payment-service/     # Payment processing microservice
│   ├── delivery-service/    # Delivery management microservice
│   ├── websocket-service/   # Real-time WebSocket service
│   └── gateway/             # API Gateway
├── android/
│   └── app/src/main/java/com/foodieapp/
│       ├── data/            # API, Models, Repository
│       ├── di/              # Hilt Dependency Injection
│       ├── ui/              # Jetpack Compose Screens
│       │   ├── auth/        # Login & Register
│       │   ├── home/        # Home & Food listing
│       │   ├── cart/        # Shopping cart
│       │   ├── orders/      # Order history & details
│       │   ├── payment/     # Payment flow
│       │   ├── tracking/    # Real-time order tracking
│       │   ├── delivery/    # Delivery partner dashboard
│       │   └── theme/       # Material3 theming
│       └── util/            # Token management, utilities
├── .github/workflows/       # CI/CD pipelines
├── docker-compose.yml       # Local development orchestration
└── README.md
```

## License

MIT License
