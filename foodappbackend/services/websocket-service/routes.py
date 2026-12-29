from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from connections import active_connections, broadcast_connections

router = APIRouter()

class ConnectionManager:
    def __init__(self):
        self.connections: dict = {}

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        if user_id not in self.connections:
            self.connections[user_id] = []
        self.connections[user_id].append(websocket)
        active_connections[user_id] = self.connections[user_id]

        # Also add to broadcast list
        broadcast_connections.append(websocket)

        print(f"✅ User {user_id} connected! Total: {len(self.connections)}")

    def disconnect(self, user_id: str, websocket: WebSocket):
        if user_id in self.connections:
            if websocket in self.connections[user_id]:
                self.connections[user_id].remove(websocket)
            if not self.connections[user_id]:
                del self.connections[user_id]
                active_connections.pop(user_id, None)

        # Remove from broadcast list
        if websocket in broadcast_connections:
            broadcast_connections.remove(websocket)

        print(f"User {user_id} disconnected!")

    async def send_to_user(self, user_id: str, message: dict):
        """Unicast - send to specific user only"""
        if user_id in self.connections:
            dead = []
            for ws in self.connections[user_id]:
                try:
                    await ws.send_json(message)
                    print(f"📤 Unicast to {user_id}: {message}")
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self.connections[user_id].remove(ws)

    async def broadcast(self, message: dict):
        """Broadcast - send to ALL connected users"""
        dead = []
        for ws in broadcast_connections:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)

        # Clean dead connections
        for ws in dead:
            if ws in broadcast_connections:
                broadcast_connections.remove(ws)

        print(f"📢 Broadcast to {len(broadcast_connections)} users: {message.get('type')}")


manager = ConnectionManager()


# ── WebSocket endpoint ────────────────────────────────────
@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    await manager.connect(user_id, websocket)

    try:
        await websocket.send_json({
            "type":    "connected",
            "message": "Connected! Listening for updates...",
            "user_id": user_id
        })

        while True:
            data = await websocket.receive_text()
            await websocket.send_json({"type": "pong", "message": "alive"})

    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)


# ── Unicast endpoint ──────────────────────────────────────
@router.post("/notify/{user_id}")
async def notify_user(user_id: str, message: dict):
    """Send to specific user only"""
    await manager.send_to_user(user_id, message)
    return {"message": f"Sent to {user_id}"}


# ── Broadcast endpoint ────────────────────────────────────
@router.post("/broadcast")
async def broadcast_message(message: dict):
    """
    Send to ALL connected users!
    Used for: trending items, flash deals, alerts
    """
    await manager.broadcast(message)
    return {
        "message":    "Broadcasted!",
        "recipients": len(broadcast_connections)
    }


# ── Trending broadcast ────────────────────────────────────
@router.post("/broadcast/trending")
async def broadcast_trending(data: dict):
    """
    Notify all users about trending item
    Example: {"item_name": "Biryani", "order_count": 47}
    """
    message = {
        "type":        "trending",
        "item_name":   data.get("item_name"),
        "order_count": data.get("order_count"),
        "message":     f"🔥 {data.get('item_name')} is trending! "
                       f"Ordered {data.get('order_count')} times in last hour!"
    }
    await manager.broadcast(message)
    return {"broadcasted": True, "recipients": len(broadcast_connections)}


# ── Flash deal broadcast ──────────────────────────────────
@router.post("/broadcast/flash-deal")
async def broadcast_flash_deal(data: dict):
    """
    Notify all users about flash deal
    Example: {"item_name": "Paneer", "discount": 20, "mins_left": 30}
    """
    message = {
        "type":      "flash_deal",
        "item_name": data.get("item_name"),
        "discount":  data.get("discount"),
        "mins_left": data.get("mins_left"),
        "message":   f"⚡ Flash Deal! {data.get('discount')}% off "
                     f"{data.get('item_name')} for next "
                     f"{data.get('mins_left')} mins!"
    }
    await manager.broadcast(message)
    return {"broadcasted": True, "recipients": len(broadcast_connections)}


# ── Connections debug ─────────────────────────────────────
@router.get("/connections")
def list_connections():
    return {
        "unicast_users":      len(active_connections),
        "broadcast_total":    len(broadcast_connections),
        "users":              list(active_connections.keys())
    }
