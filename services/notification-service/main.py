import os
import json
import time
import threading
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google.cloud import pubsub_v1

PROJECT_ID   = os.environ.get("PROJECT_ID", "foodapp-demo-2025")
SUBSCRIPTION = os.environ.get("SUBSCRIPTION", "order-notifications-sub")

app = FastAPI(title="Notification Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

notifications = []


def process_message(message):
    try:
        data = json.loads(message.data.decode("utf-8"))
        print(f"")
        print(f"🔔 NEW NOTIFICATION RECEIVED!")
        print(f"   Order ID:    {data.get('order_id')}")
        print(f"   Customer:    {data.get('customer_name')}")
        print(f"   Items:       {data.get('items')}")
        print(f"   Total:       Rs.{data.get('total')}")
        print(f"   Status:      {data.get('status')}")
        print(f"")

        notifications.append({
            "order_id":      data.get("order_id"),
            "customer_name": data.get("customer_name"),
            "items":         data.get("items"),
            "total":         data.get("total"),
            "status":        data.get("status"),
            "received_at":   time.strftime("%Y-%m-%d %H:%M:%S")
        })

        message.ack()
        print(f"✅ Message acknowledged!")

    except Exception as e:
        print(f"❌ Error processing message: {e}")
        message.nack()


def start_subscriber():
    try:
        # No credentials needed on Cloud Run
        # GCP automatically uses attached service account
        subscriber = pubsub_v1.SubscriberClient()
        subscription_path = subscriber.subscription_path(
            PROJECT_ID,
            SUBSCRIPTION
        )
        print(f"👂 Listening on {subscription_path}")

        streaming_pull = subscriber.subscribe(
            subscription_path,
            callback=process_message
        )
        streaming_pull.result()

    except Exception as e:
        print(f"❌ Subscriber error: {e}")


@app.on_event("startup")
def startup_event():
    thread = threading.Thread(target=start_subscriber, daemon=True)
    thread.start()
    print("✅ Notification subscriber started!")


@app.get("/health")
def health():
    return {
        "status":  "healthy",
        "service": "notification-service"
    }


@app.get("/notifications")
def get_notifications():
    return {
        "count":         len(notifications),
        "notifications": notifications
    }


@app.delete("/notifications")
def clear_notifications():
    notifications.clear()
    return {"message": "Notifications cleared!"}
