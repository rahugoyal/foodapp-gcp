import sys
sys.path.insert(0, "/Users/rahul/foodapp/services/order-service")
sys.path.insert(1, "/Users/rahul/foodapp")

import os
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from dotenv import load_dotenv
from database import get_db
from models import Order, OrderStatus
from schemas import PlaceOrderRequest, UpdateOrderStatus
from shared.utils.redis_client import get_cart, clear_cart, cache_order_status
from google.cloud import pubsub_v1

load_dotenv()

router = APIRouter()

PROJECT_ID  = os.getenv("PROJECT_ID", "foodapp-demo-2025")
ORDER_TOPIC = os.getenv("ORDER_TOPIC", "order-notifications")


def publish_order_event(data: dict):
    """Publish order event to Pub/Sub"""
    try:
        publisher  = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(PROJECT_ID, ORDER_TOPIC)
        message    = json.dumps(data).encode("utf-8")
        publisher.publish(topic_path, message)
        print(f"✅ Order event published: {data}")
    except Exception as e:
        print(f"❌ Pub/Sub error: {e}")


@router.post("/orders/place")
def place_order(request: PlaceOrderRequest, db: Session = Depends(get_db)):
    """
    Place order from cart
    1. Get cart from Redis
    2. Save order to PostgreSQL
    3. Clear cart from Redis
    4. Publish to Pub/Sub
    """
    # Step 1: Get cart from Redis
    cart = get_cart(request.user_id)

    if not cart["items"]:
        raise HTTPException(
            status_code=400,
            detail="Cart is empty! Add items first."
        )

    # Step 2: Save order to PostgreSQL
    order_id = f"ORD-{str(uuid.uuid4())[:8].upper()}"

    order = Order(
        order_id         = order_id,
        user_id          = request.user_id,
        items            = list(cart["items"].values()),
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
        f"{i['quantity']}x {i['name']}"
        for i in list(cart["items"].values())
    ])

    publish_order_event({
        "order_id":      order_id,
        "customer_name": request.user_id,
        "items":         items_summary,
        "total":         cart["total"],
        "status":        "ORDER_PLACED"
    })

    return {
        "message":      "Order placed successfully!",
        "order_id":     order_id,
        "items":        list(cart["items"].values()),
        "total_amount": cart["total"],
        "status":       "PLACED"
    }


@router.get("/orders/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    """Get order details"""
    order = db.query(Order).filter(
        Order.order_id == order_id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    return {
        "order_id":       order.order_id,
        "user_id":        order.user_id,
        "items":          order.items,
        "total_amount":   order.total_amount,
        "status":         order.status,
        "delivery_address": order.delivery_address,
        "created_at":     str(order.created_at)
    }


@router.get("/orders/user/{user_id}")
def get_user_orders(user_id: str, db: Session = Depends(get_db)):
    """Get all orders for a user"""
    orders = db.query(Order).filter(
        Order.user_id == user_id
    ).all()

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
    """Update order status"""
    order = db.query(Order).filter(
        Order.order_id == request.order_id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order.status = request.status
    db.commit()

    # Update Redis cache
    cache_order_status(request.order_id, request.status)

    # Publish status update
    publish_order_event({
        "order_id": request.order_id,
        "status":   request.status,
        "total":    order.total_amount
    })

    return {
        "message":  "Order status updated!",
        "order_id": request.order_id,
        "status":   request.status
    }
