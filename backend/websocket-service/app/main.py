import json
import logging
from typing import Dict, Set

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)

app = FastAPI(title="FoodieApp WebSocket Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionManager:
    """Manages WebSocket connections for real-time order tracking."""

    def __init__(self):
        # user_id -> set of WebSocket connections
        self.user_connections: Dict[int, Set[WebSocket]] = {}
        # order_id -> set of WebSocket connections (for delivery partners tracking specific orders)
        self.order_connections: Dict[int, Set[WebSocket]] = {}

    async def connect_user(self, websocket: WebSocket, user_id: int):
        await websocket.accept()
        if user_id not in self.user_connections:
            self.user_connections[user_id] = set()
        self.user_connections[user_id].add(websocket)
        logger.info(f"User {user_id} connected via WebSocket")

    async def connect_order(self, websocket: WebSocket, order_id: int):
        await websocket.accept()
        if order_id not in self.order_connections:
            self.order_connections[order_id] = set()
        self.order_connections[order_id].add(websocket)
        logger.info(f"Order {order_id} tracking connected via WebSocket")

    def disconnect_user(self, websocket: WebSocket, user_id: int):
        if user_id in self.user_connections:
            self.user_connections[user_id].discard(websocket)
            if not self.user_connections[user_id]:
                del self.user_connections[user_id]
        logger.info(f"User {user_id} disconnected from WebSocket")

    def disconnect_order(self, websocket: WebSocket, order_id: int):
        if order_id in self.order_connections:
            self.order_connections[order_id].discard(websocket)
            if not self.order_connections[order_id]:
                del self.order_connections[order_id]
        logger.info(f"Order {order_id} tracking disconnected from WebSocket")

    async def send_to_user(self, user_id: int, message: dict):
        if user_id in self.user_connections:
            disconnected = set()
            for ws in self.user_connections[user_id]:
                try:
                    await ws.send_json(message)
                except Exception:
                    disconnected.add(ws)
            for ws in disconnected:
                self.user_connections[user_id].discard(ws)

    async def send_to_order(self, order_id: int, message: dict):
        if order_id in self.order_connections:
            disconnected = set()
            for ws in self.order_connections[order_id]:
                try:
                    await ws.send_json(message)
                except Exception:
                    disconnected.add(ws)
            for ws in disconnected:
                self.order_connections[order_id].discard(ws)

    async def broadcast(self, message: dict):
        for user_id in list(self.user_connections.keys()):
            await self.send_to_user(user_id, message)


manager = ConnectionManager()


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "websocket-service"}


@app.get("/ws/stats")
def ws_stats():
    return {
        "connected_users": len(manager.user_connections),
        "tracked_orders": len(manager.order_connections),
    }


@app.websocket("/ws/user/{user_id}")
async def websocket_user(websocket: WebSocket, user_id: int):
    await manager.connect_user(websocket, user_id)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                event = message.get("event")

                if event == "ping":
                    await websocket.send_json({"event": "pong"})
                elif event == "subscribe_order":
                    order_id = message.get("order_id")
                    if order_id:
                        if order_id not in manager.order_connections:
                            manager.order_connections[order_id] = set()
                        manager.order_connections[order_id].add(websocket)
                        await websocket.send_json(
                            {
                                "event": "subscribed",
                                "order_id": order_id,
                            }
                        )
            except json.JSONDecodeError:
                await websocket.send_json({"event": "error", "message": "Invalid JSON"})
    except WebSocketDisconnect:
        manager.disconnect_user(websocket, user_id)


@app.websocket("/ws/order/{order_id}")
async def websocket_order(websocket: WebSocket, order_id: int):
    await manager.connect_order(websocket, order_id)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                event = message.get("event")

                if event == "ping":
                    await websocket.send_json({"event": "pong"})
            except json.JSONDecodeError:
                await websocket.send_json({"event": "error", "message": "Invalid JSON"})
    except WebSocketDisconnect:
        manager.disconnect_order(websocket, order_id)


# Internal endpoint for other services to push events
@app.post("/ws/notify/user/{user_id}")
async def notify_user(user_id: int, message: dict):
    await manager.send_to_user(user_id, message)
    return {"status": "sent", "user_id": user_id}


@app.post("/ws/notify/order/{order_id}")
async def notify_order(order_id: int, message: dict):
    await manager.send_to_order(order_id, message)
    return {"status": "sent", "order_id": order_id}
