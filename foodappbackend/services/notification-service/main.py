import os
from datetime import datetime
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

app = FastAPI(title="Food App - Notification Service", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple in-memory log for local development (swap for Kafka/DB later)
notification_log = []


class NotificationRequest(BaseModel):
    order_id: str
    user_id: Optional[str] = None
    status: str
    message: str
    channel: str = "log"


@app.get("/health")
def health():
    return {"status": "healthy", "service": "notification-service"}


@app.post("/notify")
def send_notification(req: NotificationRequest):
    entry = {
        "received_at": datetime.utcnow().isoformat(),
        **req.model_dump(),
    }
    notification_log.append(entry)
    print(f"[NOTIFICATION:{req.channel}] Order {req.order_id} ({req.status}): {req.message}")
    return {"status": "sent", "notification": entry}


@app.get("/notifications")
def list_notifications():
    return {"count": len(notification_log), "notifications": notification_log}
