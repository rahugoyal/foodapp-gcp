"""Notification Service — GCP Pub/Sub subscriber + Firebase Cloud Messaging (FCM).

Listens on `order-notifications-push-sub` (separate from websocket-service's
`order-notifications-sub` so BOTH receive every event!) and sends real Android
tray push notifications via FCM even when the app is closed or locked.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

EVENT_BUS = os.getenv("EVENT_BUS", "log").lower()
PROJECT_ID = os.getenv("PROJECT_ID", "foodapp-519117")
PUSH_SUBSCRIPTION = os.getenv("PUSH_SUBSCRIPTION", "order-notifications-push-sub")

DB_HOST = os.getenv("DB_HOST", "")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "foodapp")
DB_USER = os.getenv("DB_USER", "")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_SSLMODE = os.getenv("DB_SSLMODE", "require")

notification_log: list[dict] = []
_firebase_ready = False

STATUS_TEMPLATES = {
    "PLACED":           ("Order Placed!", "We've received your order and sent it to the restaurant."),
    "CONFIRMED":        ("Order Confirmed", "The restaurant accepted your order."),
    "PREPARING":        ("Preparing Your Food", "The kitchen is preparing your delicious meal."),
    "OUT_FOR_DELIVERY": ("Out for Delivery!", "Your rider is on the way with your order."),
    "DELIVERED":        ("Order Delivered!", "Enjoy your meal! Rate us in the app."),
    "CANCELLED":        ("Order Cancelled", "Your order was cancelled. Refunds process per policy."),
    "PAYMENT_SUCCESS":  ("Payment Successful", "Your payment went through smoothly."),
    "PAYMENT_FAILED":   ("Payment Failed", "Please retry payment to confirm your order."),
    "PAYMENT_REFUNDED": ("Refund Processed", "Your refund has been initiated."),
}


def _init_firebase() -> bool:
    global _firebase_ready
    if _firebase_ready:
        return True
    try:
        import firebase_admin

        if not firebase_admin._apps:
            firebase_admin.initialize_app()
        _firebase_ready = True
        return True
    except Exception as exc:
        print(f"FCM init skipped: {exc}")
        return False


def _lookup_fcm_token(user_id: str) -> Optional[str]:
    if not (DB_HOST and DB_USER and user_id):
        return None
    try:
        import psycopg2

        with psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            sslmode=DB_SSLMODE,
            connect_timeout=15,
        ) as conn, conn.cursor() as cur:
            cur.execute("SELECT fcm_token FROM users WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
            return row[0] if row and row[0] else None
    except Exception as exc:
        print(f"FCM token lookup failed: {exc}")
        return None


def send_fcm_push(user_id: str, order_id: str, status: str, message: str | None = None) -> bool:
    token = _lookup_fcm_token(user_id)
    if not token or not _init_firebase():
        return False
    title, default_body = STATUS_TEMPLATES.get(status, ("Order Update", f"Status: {status}"))
    body = message or default_body
    try:
        from firebase_admin import messaging

        msg = messaging.Message(
            token=token,
            notification=messaging.Notification(title=title, body=body),
            data={"order_id": str(order_id), "status": str(status)},
            android=messaging.AndroidConfig(
                priority="high",
                notification=messaging.AndroidNotification(
                    channel_id="order_updates",
                    sound="default",
                ),
            ),
        )
        msg_id = messaging.send(msg)
        print(f"[FCM] Sent {status} push for {order_id} -> {msg_id}")
        return True
    except Exception as exc:
        print(f"[FCM] Send failed for {order_id}: {exc}")
        return False


async def _start_pubsub_push_listener() -> None:
    from google.cloud import pubsub_v1

    subscriber = pubsub_v1.SubscriberClient()
    sub_path = subscriber.subscription_path(PROJECT_ID, PUSH_SUBSCRIPTION)
    print(f"Notification push listener subscribed to: {sub_path}")

    def callback(message):
        try:
            data = json.loads(message.data.decode("utf-8"))
            user_id = str(data.get("user_id") or "")
            order_id = str(data.get("order_id") or "")
            status = str(data.get("status") or "")
            custom_msg = data.get("message")
            pushed = send_fcm_push(user_id, order_id, status, custom_msg) if user_id else False
            notification_log.append({
                "received_at": datetime.now(timezone.utc).isoformat(),
                "order_id": order_id,
                "user_id": user_id,
                "status": status,
                "fcm_sent": pushed,
            })
            message.ack()
        except Exception as exc:
            print(f"[PUBSUB-PUSH] Error: {exc}")
            message.nack()

    subscriber.subscribe(sub_path, callback=callback)
    while True:
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if EVENT_BUS == "pubsub":
        task = asyncio.create_task(_start_pubsub_push_listener())
    yield
    if task:
        task.cancel()


app = FastAPI(title="Food App - Notification Service", version="2.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class NotificationRequest(BaseModel):
    order_id: str
    user_id: Optional[str] = None
    status: str
    message: str
    channel: str = "fcm"


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "notification-service",
        "event_bus": EVENT_BUS,
    }


@app.post("/notify")
def send_notification(req: NotificationRequest):
    pushed = False
    if req.user_id:
        pushed = send_fcm_push(req.user_id, req.order_id, req.status, req.message)
    entry = {
        "received_at": datetime.now(timezone.utc).isoformat(),
        "fcm_sent": pushed,
        **req.model_dump(),
    }
    notification_log.append(entry)
    print(f"[NOTIFICATION:{req.channel}] Order {req.order_id} ({req.status}) pushed={pushed}")
    return {"status": "sent", "notification": entry}


@app.post("/pubsub/push")
async def pubsub_push(request: Request):
    """HTTP push endpoint for GCP Pub/Sub (wakes Cloud Run even from minScale=0!)."""
    try:
        envelope = await request.json()
        raw_data = envelope.get("message", {}).get("data", "")
        if not raw_data:
            return {"status": "ignored", "reason": "empty message"}
        data = json.loads(base64.b64decode(raw_data).decode("utf-8"))
        user_id = str(data.get("user_id") or "")
        order_id = str(data.get("order_id") or "")
        status = str(data.get("status") or "")
        custom_msg = data.get("message")
        pushed = send_fcm_push(user_id, order_id, status, custom_msg) if user_id else False
        notification_log.append({
            "received_at": datetime.now(timezone.utc).isoformat(),
            "order_id": order_id,
            "user_id": user_id,
            "status": status,
            "fcm_sent": pushed,
            "via": "pubsub_http_push",
        })
        return {"status": "ok", "order_id": order_id, "fcm_sent": pushed}
    except Exception as exc:
        print(f"[PUBSUB-HTTP-PUSH] Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/notifications")
def list_notifications():
    return {"count": len(notification_log), "notifications": notification_log[-50:]}
