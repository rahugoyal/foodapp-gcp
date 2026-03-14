import os

import httpx
from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="FoodieApp API Gateway", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Service URLs (configurable via environment variables)
AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8001")
FOOD_SERVICE_URL = os.getenv("FOOD_SERVICE_URL", "http://food-service:8002")
ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://order-service:8003")
PAYMENT_SERVICE_URL = os.getenv("PAYMENT_SERVICE_URL", "http://payment-service:8004")
DELIVERY_SERVICE_URL = os.getenv("DELIVERY_SERVICE_URL", "http://delivery-service:8005")
WEBSOCKET_SERVICE_URL = os.getenv("WEBSOCKET_SERVICE_URL", "http://websocket-service:8006")

ROUTE_MAP = {
    "/auth": AUTH_SERVICE_URL,
    "/food": FOOD_SERVICE_URL,
    "/cart": ORDER_SERVICE_URL,
    "/orders": ORDER_SERVICE_URL,
    "/payments": PAYMENT_SERVICE_URL,
    "/delivery": DELIVERY_SERVICE_URL,
    "/ws": WEBSOCKET_SERVICE_URL,
}


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "api-gateway"}


@app.get("/services")
async def list_services():
    services = {}
    async with httpx.AsyncClient(timeout=5.0) as client:
        for name, url in [
            ("auth", AUTH_SERVICE_URL),
            ("food", FOOD_SERVICE_URL),
            ("order", ORDER_SERVICE_URL),
            ("payment", PAYMENT_SERVICE_URL),
            ("delivery", DELIVERY_SERVICE_URL),
            ("websocket", WEBSOCKET_SERVICE_URL),
        ]:
            try:
                resp = await client.get(f"{url}/health")
                services[name] = resp.json()
            except Exception:
                services[name] = {"status": "unreachable"}
    return services


async def _proxy_request(request: Request, target_url: str) -> Response:
    """Proxy HTTP request to the target service."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        url = f"{target_url}{request.url.path}"
        if request.url.query:
            url += f"?{request.url.query}"

        headers = dict(request.headers)
        headers.pop("host", None)

        body = await request.body()

        resp = await client.request(
            method=request.method,
            url=url,
            headers=headers,
            content=body,
        )

        return Response(
            content=resp.content,
            status_code=resp.status_code,
            headers=dict(resp.headers),
        )


# Auth routes
@app.api_route("/auth/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def auth_proxy(request: Request, path: str):
    return await _proxy_request(request, AUTH_SERVICE_URL)


# Food routes
@app.api_route("/food/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def food_proxy(request: Request, path: str):
    return await _proxy_request(request, FOOD_SERVICE_URL)


# Cart routes
@app.api_route("/cart/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def cart_proxy(request: Request, path: str):
    return await _proxy_request(request, ORDER_SERVICE_URL)


@app.api_route("/cart", methods=["GET", "POST", "PUT", "DELETE"])
async def cart_root_proxy(request: Request):
    return await _proxy_request(request, ORDER_SERVICE_URL)


# Order routes
@app.api_route("/orders/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def orders_proxy(request: Request, path: str):
    return await _proxy_request(request, ORDER_SERVICE_URL)


@app.api_route("/orders", methods=["GET", "POST", "PUT", "DELETE"])
async def orders_root_proxy(request: Request):
    return await _proxy_request(request, ORDER_SERVICE_URL)


# Payment routes
@app.api_route("/payments/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def payments_proxy(request: Request, path: str):
    return await _proxy_request(request, PAYMENT_SERVICE_URL)


# Delivery routes
@app.api_route("/delivery/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def delivery_proxy(request: Request, path: str):
    return await _proxy_request(request, DELIVERY_SERVICE_URL)


# WebSocket proxy
@app.websocket("/ws/{path:path}")
async def websocket_proxy(websocket: WebSocket, path: str):
    ws_url = WEBSOCKET_SERVICE_URL.replace("http://", "ws://").replace("https://", "wss://")
    target = f"{ws_url}/ws/{path}"

    await websocket.accept()

    import websockets

    try:
        async with websockets.connect(target) as ws_target:
            import asyncio

            async def forward_to_target():
                try:
                    while True:
                        data = await websocket.receive_text()
                        await ws_target.send(data)
                except WebSocketDisconnect:
                    await ws_target.close()

            async def forward_to_client():
                try:
                    async for message in ws_target:
                        await websocket.send_text(message)
                except Exception:
                    pass

            await asyncio.gather(forward_to_target(), forward_to_client())
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass
