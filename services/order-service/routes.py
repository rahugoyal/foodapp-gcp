import sys
sys.path.insert(0, "/Users/rahul/foodapp/services/order-service")
sys.path.insert(1, "/Users/rahul/foodapp")

import os
import json
import uuid
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from dotenv import load_dotenv
from database import get_db
from models import Order, OrderStatus
from schemas import PlaceOrderRequest, UpdateOrderStatus
from shared.utils.redis_client import get_cart, clear_cart, cache_order_status
from google.cloud import pubsub_v1
from datetime import datetime

load_dotenv()

router = APIRouter()

PROJECT_ID        = os.getenv("PROJECT_ID", "foodapp-demo-2025")
ORDER_TOPIC       = os.getenv("ORDER_TOPIC", "order-notifications")
GRAPH_SERVICE_URL = os.getenv("GRAPH_SERVICE_URL", "https://graph-service-r2kti67b4a-el.a.run.app")


def publish_order_event(data: dict):
    try:
        publisher  = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(PROJECT_ID, ORDER_TOPIC)
        message    = json.dumps(data).encode("utf-8")
        publisher.publish(topic_path, message)
        print(f"✅ Order event published: {data}")
    except Exception as e:
        print(f"❌ Pub/Sub error: {e}")


def sync_order_to_graph(order_id: str, user_id: str, items: list,
                         total_amount: float, status: str,
                         delivery_address: str, created_at: str):
    """Fire and forget — never block order placement if graph fails"""
    try:
        payload = {
            "order_id":         order_id,
            "user_id":          user_id,
            "items":            items,
            "total_amount":     total_amount,
            "status":           status,
            "delivery_address": delivery_address,
            "created_at":       created_at
        }
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(f"{GRAPH_SERVICE_URL}/graph/sync-order", json=payload)
            print(f"✅ Graph sync-order: {resp.status_code}")
    except Exception as e:
        print(f"⚠️ Graph sync-order failed (non-critical): {e}")


def sync_status_to_graph(order_id: str, from_status: str, to_status: str):
    """Fire and forget — never block status update if graph fails"""
    try:
        payload = {
            "order_id":    order_id,
            "from_status": from_status,
            "to_status":   to_status,
            "triggered_by": "delivery_agent",
            "at":          datetime.utcnow().isoformat()
        }
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(f"{GRAPH_SERVICE_URL}/graph/sync-status", json=payload)
            print(f"✅ Graph sync-status: {resp.status_code}")
    except Exception as e:
        print(f"⚠️ Graph sync-status failed (non-critical): {e}")


@router.post("/orders/place")
def place_order(request: PlaceOrderRequest, db: Session = Depends(get_db)):
    # Step 1: Get cart from Redis
    cart = get_cart(request.user_id)

    if not cart["items"]:
        raise HTTPException(status_code=400, detail="Cart is empty! Add items first.")

    # Step 2: Save order to PostgreSQL
    order_id = f"ORD-{str(uuid.uuid4())[:8].upper()}"
    items_list = list(cart["items"].values())

    order = Order(
        order_id         = order_id,
        user_id          = request.user_id,
        items            = items_list,
        total_amount     = cart["total"],
        status           = OrderStatus.PLACED,
        delivery_address = request.delivery_address
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    # Step 3: Cache order status in Redis
    cache_order_status(order_id, OrderStatus.PLACED)

    # Step 4: Clear cart
    clear_cart(request.user_id)

    # Step 5: Publish to Pub/Sub
    items_summary = ", ".join([
        f"{i['quantity']}x {i['name']}" for i in items_list
    ])
    publish_order_event({
        "order_id":      order_id,
        "customer_name": request.user_id,
        "items":         items_summary,
        "total":         cart["total"],
        "status":        "ORDER_PLACED"
    })

    # Step 6: Sync to context graph (non-blocking)
    created_at = str(order.created_at)
    sync_order_to_graph(
        order_id         = order_id,
        user_id          = request.user_id,
        items            = items_list,
        total_amount     = cart["total"],
        status           = "PLACED",
        delivery_address = request.delivery_address,
        created_at       = created_at
    )

    return {
        "message":      "Order placed successfully!",
        "order_id":     order_id,
        "items":        items_list,
        "total_amount": cart["total"],
        "status":       "PLACED"
    }


@router.get("/orders/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return {
        "order_id":         order.order_id,
        "user_id":          order.user_id,
        "items":            order.items,
        "total_amount":     order.total_amount,
        "status":           order.status,
        "delivery_address": order.delivery_address,
        "created_at":       str(order.created_at)
    }


@router.get("/orders/user/{user_id}")
def get_user_orders(user_id: str, db: Session = Depends(get_db)):
    orders = db.query(Order).filter(Order.user_id == user_id).all()
    return {
        "user_id": user_id,
        "total":   len(orders),
        "orders":  [{
            "order_id":     o.order_id,
            "total_amount": o.total_amount,
            "status":       o.status,
            "created_at":   str(o.created_at)
        } for o in orders]
    }


@router.put("/orders/status")
def update_status(request: UpdateOrderStatus, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.order_id == request.order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    old_status = order.status
    order.status = request.status
    db.commit()

    # Update Redis cache
    cache_order_status(request.order_id, request.status)

    # Publish status update to Pub/Sub
    publish_order_event({
        "order_id": request.order_id,
        "status":   request.status,
        "total":    order.total_amount
    })

    # Sync status transition to context graph (non-blocking)
    sync_status_to_graph(
        order_id    = request.order_id,
        from_status = old_status,
        to_status   = request.status
    )

    return {
        "message":  "Order status updated!",
        "order_id": request.order_id,
        "status":   request.status
    }
