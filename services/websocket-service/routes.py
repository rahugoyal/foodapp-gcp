from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from connections import active_connections
import json

router = APIRouter()


# ─────────────────────────────────────────
# WebSocket Connection Manager
# ─────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        # user_id → list of websocket connections
        # one user can have multiple devices!
        self.connections: dict = {}

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        if user_id not in self.connections:
            self.connections[user_id] = []
        self.connections[user_id].append(websocket)
        active_connections[user_id] = self.connections[user_id]
        print(f"✅ User {user_id} connected! Total: {len(self.connections)}")

    def disconnect(self, user_id: str, websocket: WebSocket):
        if user_id in self.connections:
            self.connections[user_id].remove(websocket)
            if not self.connections[user_id]:
                del self.connections[user_id]
                del active_connections[user_id]
        print(f"❌ User {user_id} disconnected!")

    async def send_to_user(self, user_id: str, message: dict):
        if user_id in self.connections:
            dead = []
            for ws in self.connections[user_id]:
                try:
                    await ws.send_json(message)
                    print(f"📤 Sent to {user_id}: {message}")
                except:
                    dead.append(ws)
            for ws in dead:
                self.connections[user_id].remove(ws)


manager = ConnectionManager()


# ─────────────────────────────────────────
# ROUTE 1: WebSocket endpoint
# WS /ws/{user_id}
# ─────────────────────────────────────────

@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    """
    Customer connects here to receive real-time updates
    ws://localhost:8007/ws/bb1893e6-...
    """
    await manager.connect(user_id, websocket)

    try:
        # Send welcome message
        await websocket.send_json({
            "type": "connected",
            "message": f"Connected! Listening for order updates...",
            "user_id": user_id
        })

        # Keep connection alive - wait for messages
        while True:
            data = await websocket.receive_text()
            # Echo back (ping/pong to keep alive)
            await websocket.send_json({
                "type": "pong",
                "message": "alive"
            })

    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)


# ─────────────────────────────────────────
# ROUTE 2: Manual push (for testing)
# POST /notify/{user_id}
# ─────────────────────────────────────────

@router.post("/notify/{user_id}")
async def notify_user(user_id: str, message: dict):
    """
    Manually push message to connected user
    Used for testing without Pub/Sub
    """
    await manager.send_to_user(user_id, message)
    return {"message": f"Sent to {user_id}"}


# ─────────────────────────────────────────
# ROUTE 3: List connections (debug)
# GET /connections
# ─────────────────────────────────────────

@router.get("/connections")
def list_connections():
    return {
        "total": len(active_connections),
        "users": list(active_connections.keys())
    }
