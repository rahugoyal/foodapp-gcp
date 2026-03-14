import os
import json
import logging
from typing import Callable, Optional

from google.cloud import pubsub_v1
from google.api_core.exceptions import AlreadyExists

logger = logging.getLogger(__name__)

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "foodie-app-project")
USE_EMULATOR = os.getenv("PUBSUB_EMULATOR_HOST") is not None


class PubSubPublisher:
    """Publishes messages to Google Cloud Pub/Sub topics."""

    def __init__(self):
        self.publisher = pubsub_v1.PublisherClient()

    def publish(self, topic_name: str, data: dict, **attributes: str) -> str:
        topic_path = self.publisher.topic_path(PROJECT_ID, topic_name)
        message_bytes = json.dumps(data).encode("utf-8")
        future = self.publisher.publish(topic_path, message_bytes, **attributes)
        message_id = future.result()
        logger.info(f"Published message {message_id} to {topic_name}")
        return message_id

    def create_topic(self, topic_name: str) -> None:
        topic_path = self.publisher.topic_path(PROJECT_ID, topic_name)
        try:
            self.publisher.create_topic(request={"name": topic_path})
            logger.info(f"Created topic {topic_name}")
        except AlreadyExists:
            logger.info(f"Topic {topic_name} already exists")


class PubSubSubscriber:
    """Subscribes to Google Cloud Pub/Sub topics."""

    def __init__(self):
        self.subscriber = pubsub_v1.SubscriberClient()

    def create_subscription(self, topic_name: str, subscription_name: str) -> None:
        topic_path = self.subscriber.topic_path(PROJECT_ID, topic_name)  # type: ignore[attr-defined]
        subscription_path = self.subscriber.subscription_path(PROJECT_ID, subscription_name)
        try:
            self.subscriber.create_subscription(
                request={"name": subscription_path, "topic": topic_path}
            )
            logger.info(f"Created subscription {subscription_name}")
        except AlreadyExists:
            logger.info(f"Subscription {subscription_name} already exists")

    def subscribe(self, subscription_name: str, callback: Callable) -> None:
        subscription_path = self.subscriber.subscription_path(PROJECT_ID, subscription_name)
        streaming_pull_future = self.subscriber.subscribe(subscription_path, callback=callback)
        logger.info(f"Listening on {subscription_name}")
        try:
            streaming_pull_future.result()
        except Exception as e:
            streaming_pull_future.cancel()
            logger.error(f"Subscription {subscription_name} error: {e}")


# Event topic names
TOPIC_ORDER_CREATED = "order-created"
TOPIC_ORDER_STATUS_UPDATED = "order-status-updated"
TOPIC_PAYMENT_COMPLETED = "payment-completed"
TOPIC_PAYMENT_FAILED = "payment-failed"
TOPIC_DELIVERY_ASSIGNED = "delivery-assigned"
TOPIC_DELIVERY_STATUS_UPDATED = "delivery-status-updated"

ALL_TOPICS = [
    TOPIC_ORDER_CREATED,
    TOPIC_ORDER_STATUS_UPDATED,
    TOPIC_PAYMENT_COMPLETED,
    TOPIC_PAYMENT_FAILED,
    TOPIC_DELIVERY_ASSIGNED,
    TOPIC_DELIVERY_STATUS_UPDATED,
]


def init_topics() -> None:
    """Initialize all Pub/Sub topics."""
    publisher = PubSubPublisher()
    for topic in ALL_TOPICS:
        publisher.create_topic(topic)


def publish_event(topic_name: str, data: dict, **attributes: str) -> Optional[str]:
    """Convenience function to publish an event."""
    try:
        publisher = PubSubPublisher()
        return publisher.publish(topic_name, data, **attributes)
    except Exception as e:
        logger.error(f"Failed to publish to {topic_name}: {e}")
        return None
