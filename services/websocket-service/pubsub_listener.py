import os
import json
import asyncio
from google.cloud import pubsub_v1

PROJECT_ID   = os.getenv("PROJECT_ID", "foodapp-demo-2025")
SUBSCRIPTION = os.getenv("PUBSUB_SUBSCRIPTION", "order-notifications-sub")

main_loop = None

async def start_pubsub_listener():
    global main_loop
    main_loop = asyncio.get_event_loop()

    from routes import manager

    subscriber    = pubsub_v1.SubscriberClient()
    subscription_path = subscriber.subscription_path(PROJECT_ID, SUBSCRIPTION)

    print(f"👂 Listening on Pub/Sub: {subscription_path}")

    def callback(message):
        try:
            data     = json.loads(message.data.decode("utf-8"))
            print(f"📨 Pub/Sub message: {data}")

            user_id  = data.get("user_id")
            order_id = data.get("order_id")
            status   = data.get("status")
            event    = data.get("event", "ORDER_UPDATE")

            # ── Unicast: order updates to specific user ───
            if user_id:
                notification = {
                    "type":     event,
                    "order_id": order_id,
                    "status":   status,
                    "message":  get_status_message(status),
                    "data":     data
                }
                future = asyncio.run_coroutine_threadsafe(
                    manager.send_to_user(user_id, notification),
                    main_loop
                )
                future.result(timeout=5)
                print(f"✅ Unicast to {user_id}")

            # ── Broadcast: order placed = update trending ─
            if event == "ORDER_PLACED" or status == "PLACED":
                items_summary = data.get("items", "")
                broadcast_msg = {
                    "type":    "new_order",
                    "message": f"🛍️ New order just placed!",
                    "items":   items_summary
                }
                future = asyncio.run_coroutine_threadsafe(
                    manager.broadcast(broadcast_msg),
                    main_loop
                )
                future.result(timeout=5)
                print(f"📢 Broadcast: new order")

            message.ack()

        except Exception as e:
            print(f"❌ Error: {e}")
            message.nack()

    subscriber.subscribe(subscription_path, callback=callback)

    while True:
        await asyncio.sleep(1)


def get_status_message(status: str) -> str:
    messages = {
        "PLACED":           "🎉 Order placed successfully!",
        "CONFIRMED":        "✅ Order confirmed!",
        "PREPARING":        "👨‍🍳 Restaurant is preparing your order!",
        "OUT_FOR_DELIVERY": "🚗 Your order is on the way!",
        "DELIVERED":        "✅ Order delivered! Enjoy your meal!",
        "CANCELLED":        "❌ Order cancelled."
    }
    return messages.get(status, f"Order status: {status}")
