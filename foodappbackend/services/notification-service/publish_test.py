import json
import os
from google.cloud import pubsub_v1

PROJECT_ID = "foodapp-demo-2025"
TOPIC      = "order-notifications"

def publish_test_order():
    publisher = pubsub_v1.PublisherClient()
    topic_path = publisher.topic_path(PROJECT_ID, TOPIC)

    # Fake order notification
    message = {
        "order_id":      "ORD-001",
        "customer_name": "Rahul Sharma",
        "items":         "2x Margherita Pizza, 1x Coke",
        "total":         599,
        "status":        "ORDER_PLACED"
    }

    data = json.dumps(message).encode("utf-8")
    future = publisher.publish(topic_path, data)
    print(f"✅ Message published! ID: {future.result()}")
    print(f"   Order: {message}")

if __name__ == "__main__":
    publish_test_order()
