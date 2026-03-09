import os
import json
import asyncio
from google.cloud import pubsub_v1

PROJECT_ID   = os.getenv("PROJECT_ID", "foodapp-demo-2025")
SUBSCRIPTION = os.getenv("PUBSUB_SUBSCRIPTION", "order-notifications-sub")

# Global event loop reference
main_loop = None

async def start_pubsub_listener():
    """
    Listens to Pub/Sub for order status updates
    """
    global main_loop
    main_loop = asyncio.get_event_loop()

    from routes import manager

    subscriber = pubsub_v1.SubscriberClient()
    subscription_path = subscriber.subscription_path(PROJECT_ID, SUBSCRIPTION)

    print(f"👂 Listening on Pub/Sub: {subscription_path}")

    def callback(message):
        try:
            data = json.loads(message.data.decode("utf-8"))
            print(f"📨 Pub/Sub message received: {data}")

            user_id  = data.get("user_id")
            order_id = data.get("order_id")
            status   = data.get("status")
            event    = data.get("event", "ORDER_UPDATE")

            if user_id:
                notification = {
                    "type":     event,
                    "order_id": order_id,
                    "status":   status,
                    "message":  get_message(status),
                    "data":     data
                }

                # Use main event loop to run coroutine from thread
                future = asyncio.run_coroutine_threadsafe(
                    manager.send_to_user(user_id, notification),
                    main_loop
                )
                future.result(timeout=5)
                print(f"✅ Pushed to user {user_id}")

            message.ack()

        except Exception as e:
            print(f"❌ Error processing message: {e}")
            message.nack()

    subscriber.subscribe(subscription_path, callback=callback)

    # Keep listener alive
    while True:
        await asyncio.sleep(1)


def get_message(status: str) -> str:
    messages = {
        "PLACED":           "🎉 Order placed successfully!",
        "PREPARING":        "👨‍🍳 Restaurant is preparing your order!",
        "OUT_FOR_DELIVERY": "🚗 Your order is on the way!",
        "DELIVERED":        "✅ Order delivered! Enjoy your meal!",
        "CANCELLED":        "❌ Order cancelled."
    }
    return messages.get(status, f"Order status: {status}")
