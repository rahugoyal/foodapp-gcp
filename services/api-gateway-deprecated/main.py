import os
import httpx
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

# Service URLs
USER_SERVICE_URL     = os.getenv("USER_SERVICE_URL",     "http://localhost:8001")
MENU_SERVICE_URL     = os.getenv("MENU_SERVICE_URL",     "http://localhost:8001")
CART_SERVICE_URL     = os.getenv("CART_SERVICE_URL",     "http://localhost:8002")
ORDER_SERVICE_URL    = os.getenv("ORDER_SERVICE_URL",    "http://localhost:8003")
PAYMENT_SERVICE_URL  = os.getenv("PAYMENT_SERVICE_URL",  "http://localhost:8004")
DELIVERY_SERVICE_URL = os.getenv("DELIVERY_SERVICE_URL", "http://localhost:8005")

app = FastAPI(
    title="Food App - API Gateway",
    description="Single entry point for all Food App services",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


async def proxy(request: Request, target_url: str) -> Response:
    """Forward request to target service and return response"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Build forwarded request
        url     = f"{target_url}{request.url.path.replace('/api', '', 1)}"
        if request.url.query:
            url += f"?{request.url.query}"

        headers = dict(request.headers)
        headers.pop("host", None)

        body = await request.body()

        try:
            response = await client.request(
                method  = request.method,
                url     = url,
                headers = headers,
                content = body
            )
            return Response(
                content    = response.content,
                status_code = response.status_code,
                headers    = dict(response.headers),
                media_type = response.headers.get("content-type")
            )
        except httpx.ConnectError:
            raise HTTPException(
                status_code = 503,
                detail      = f"Service unavailable: {target_url}"
            )
        except httpx.TimeoutException:
            raise HTTPException(
                status_code = 504,
                detail      = "Service timed out"
            )


# ─── Health Check ───────────────────────────────────────────
@app.get("/health")
async def health():
    return {
        "status":  "healthy",
        "service": "api-gateway",
        "routes": {
            "/api/auth/*":     USER_SERVICE_URL,
            "/api/users/*":    USER_SERVICE_URL,
            "/api/menu/*":     MENU_SERVICE_URL,
            "/api/cart/*":     CART_SERVICE_URL,
            "/api/orders/*":   ORDER_SERVICE_URL,
            "/api/payments/*": PAYMENT_SERVICE_URL,
            "/api/delivery/*": DELIVERY_SERVICE_URL
        }
    }


# ─── Auth Routes → User Service ─────────────────────────────
@app.api_route("/api/auth/{path:path}", methods=["GET","POST","PUT","DELETE"])
async def auth_routes(request: Request, path: str):
    return await proxy(request, USER_SERVICE_URL)


# ─── User Routes → User Service ─────────────────────────────
@app.api_route("/api/users/{path:path}", methods=["GET","POST","PUT","DELETE"])
async def user_routes(request: Request, path: str):
    return await proxy(request, USER_SERVICE_URL)


# ─── Menu Routes → Menu Service ─────────────────────────────
@app.api_route("/api/menu/{path:path}", methods=["GET","POST","PUT","DELETE"])
async def menu_routes(request: Request, path: str):
    return await proxy(request, MENU_SERVICE_URL)


# ─── Cart Routes → Cart Service ─────────────────────────────
@app.api_route("/api/cart/{path:path}", methods=["GET","POST","PUT","DELETE"])
async def cart_routes(request: Request, path: str):
    return await proxy(request, CART_SERVICE_URL)


# ─── Order Routes → Order Service ───────────────────────────
@app.api_route("/api/orders/{path:path}", methods=["GET","POST","PUT","DELETE"])
async def order_routes(request: Request, path: str):
    return await proxy(request, ORDER_SERVICE_URL)


# ─── Payment Routes → Payment Service ───────────────────────
@app.api_route("/api/payments/{path:path}", methods=["GET","POST","PUT","DELETE"])
async def payment_routes(request: Request, path: str):
    return await proxy(request, PAYMENT_SERVICE_URL)


# ─── Delivery Routes → Delivery Service ─────────────────────
@app.api_route("/api/delivery/{path:path}", methods=["GET","POST","PUT","DELETE"])
async def delivery_routes(request: Request, path: str):
    return await proxy(request, DELIVERY_SERVICE_URL)
