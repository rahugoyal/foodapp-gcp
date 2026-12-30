from pathlib import Path
import sys
from typing import Optional

SERVICE_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVICE_DIR.parent.parent
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(1, str(ROOT_DIR))

import os
import json
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from dotenv import load_dotenv
from database import get_db
from models import Order, OrderIdempotencyKey, OrderStatus
from schemas import PlaceOrderRequest, UpdateOrderStatus
from shared.utils.redis_client import get_cart, clear_cart, cache_order_status

load_dotenv()

router = APIRouter()

PROJECT_ID        = os.getenv("PROJECT_ID", "foodapp-519117")
ORDER_TOPIC       = os.getenv("ORDER_TOPIC", "order-notifications")
EVENT_BUS         = os.getenv("EVENT_BUS", "log").lower()

ALLOWED_TRANSITIONS = {
    OrderStatus.PLACED:           {OrderStatus.CONFIRMED, OrderStatus.CANCELLED},
    OrderStatus.CONFIRMED:        {OrderStatus.PREPARING, OrderStatus.CANCELLED},
    OrderStatus.PREPARING:        {OrderStatus.OUT_FOR_DELIVERY, OrderStatus.CANCELLED},
    OrderStatus.OUT_FOR_DELIVERY: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED:        set(),
    OrderStatus.CANCELLED:        set(),
}


DELIVERY_STATUSES = {OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED}


def _verify_user_access(
    requested_user_id: str,
    x_user_id: Optional[str],
    x_user_role: Optional[str] = None,
):
    if x_user_role in {"support_admin", "delivery_partner"}:
        return
    if x_user_id and x_user_id != requested_user_id:
        raise HTTPException(status_code=403, detail="Forbidden: user mismatch")


def publish_order_event(data: dict):
    if EVENT_BUS == "pubsub":
        try:
            from google.cloud import pubsub_v1
            publisher  = pubsub_v1.PublisherClient()
            topic_path = publisher.topic_path(PROJECT_ID, ORDER_TOPIC)
            message    = json.dumps(data).encode("utf-8")
            publisher.publish(topic_path, message)
            print(f"Order event published to Pub/Sub: {data}")
        except Exception as e:
            print(f"Pub/Sub error: {e}")
    else:
        print(f"[EVENT:{EVENT_BUS}] {ORDER_TOPIC}: {json.dumps(data)}")


@router.post("/orders/place")
def place_order(
    request: PlaceOrderRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None),
    x_idempotency_key: Optional[str] = Header(None),
):
    _verify_user_access(request.user_id, x_user_id)

    # Step 0: Server-side idempotency check (prevents duplicate orders on retries)
    idem_key = x_idempotency_key.strip()[:128] if x_idempotency_key else None
    if idem_key:
        existing_idem = (
            db.query(OrderIdempotencyKey)
            .filter(OrderIdempotencyKey.idempotency_key == idem_key)
            .first()
        )
        if existing_idem:
            if existing_idem.user_id != request.user_id:
                raise HTTPException(
                    status_code=409,
                    detail="Idempotency key already used by another user",
                )
            replayed = dict(existing_idem.response_payload)
            replayed["replayed"] = True
            return replayed

    # Step 1: Get cart from Redis
    cart = get_cart(request.user_id)

    if not cart["items"]:
        raise HTTPException(status_code=400, detail="Cart is empty! Add items first.")

    # Step 2: Save order (+ idempotency record in the same DB transaction)
    order_id = f"ORD-{str(uuid.uuid4())[:8].upper()}"
    items_list = list(cart["items"].values())

    response_payload = {
        "message":      "Order placed successfully!",
        "order_id":     order_id,
        "items":        items_list,
        "total_amount": cart["total"],
        "status":       OrderStatus.PLACED.value,
    }

    order = Order(
        order_id         = order_id,
        user_id          = request.user_id,
        items            = items_list,
        total_amount     = cart["total"],
        status           = OrderStatus.PLACED,
        delivery_address = request.delivery_address
    )
    db.add(order)
    if idem_key:
        db.add(OrderIdempotencyKey(
            idempotency_key=idem_key,
            user_id=request.user_id,
            order_id=order_id,
            response_payload=response_payload,
        ))
    db.commit()
    db.refresh(order)

    # Step 3: Cache order status in Redis
    cache_order_status(order_id, OrderStatus.PLACED.value)

    # Step 4: Clear cart
    clear_cart(request.user_id)

    # Step 5: Publish event (in background)
    items_summary = ", ".join([
        f"{i['quantity']}x {i['name']}" for i in items_list
    ])
    background_tasks.add_task(publish_order_event, {
        "order_id":      order_id,
        "user_id":       request.user_id,
        "customer_name": request.user_id,
        "items":         items_summary,
        "total":         cart["total"],
        "status":        OrderStatus.PLACED.value
    })

    return response_payload


@router.get("/orders/all")
def list_all_orders(
    db: Session = Depends(get_db),
    x_user_role: Optional[str] = Header(None),
):
    """List all orders for delivery_partner and support_admin dashboards."""
    role = (x_user_role or "customer").lower()
    if role not in {"support_admin", "delivery_partner"}:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: requires delivery_partner or support_admin role",
        )
    orders = db.query(Order).order_by(Order.created_at.desc()).limit(100).all()
    return {
        "user_id": "all",
        "total":   len(orders),
        "orders":  [{
            "order_id":         o.order_id,
            "user_id":          o.user_id,
            "total_amount":     o.total_amount,
            "status":           o.status.value if isinstance(o.status, OrderStatus) else o.status,
            "delivery_address": o.delivery_address,
            "created_at":       str(o.created_at),
        } for o in orders]
    }


@router.get("/orders/{order_id}")
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None),
    x_user_role: Optional[str] = Header(None),
):
    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    _verify_user_access(order.user_id, x_user_id, x_user_role)
    return {
        "order_id":         order.order_id,
        "user_id":          order.user_id,
        "items":            order.items,
        "total_amount":     order.total_amount,
        "status":           order.status.value if isinstance(order.status, OrderStatus) else order.status,
        "delivery_address": order.delivery_address,
        "created_at":       str(order.created_at)
    }


@router.get("/orders/user/{user_id}")
def get_user_orders(
    user_id: str,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None),
):
    _verify_user_access(user_id, x_user_id)
    orders = db.query(Order).filter(Order.user_id == user_id).order_by(Order.created_at.desc()).all()
    return {
        "user_id": user_id,
        "total":   len(orders),
        "orders":  [{
            "order_id":     o.order_id,
            "total_amount": o.total_amount,
            "status":       o.status.value if isinstance(o.status, OrderStatus) else o.status,
            "created_at":   str(o.created_at)
        } for o in orders]
    }


@router.put("/orders/status")
def update_status(
    request: UpdateOrderStatus,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None),
    x_user_role: Optional[str] = Header(None),
):
    order = db.query(Order).filter(Order.order_id == request.order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    old_status = order.status if isinstance(order.status, OrderStatus) else OrderStatus(order.status)
    new_status = request.status

    # Strict RBAC enforcement
    role = (x_user_role or "customer").lower()
    if role == "support_admin":
        pass
    elif role == "delivery_partner":
        if new_status not in DELIVERY_STATUSES:
            raise HTTPException(
                status_code=403,
                detail="Delivery partners may only set OUT_FOR_DELIVERY or DELIVERED",
            )
    else:
        if x_user_id and x_user_id != order.user_id:
            raise HTTPException(status_code=403, detail="Forbidden: cannot modify another user's order")
        if new_status != OrderStatus.CANCELLED:
            raise HTTPException(
                status_code=403,
                detail="Customers may only cancel their own order",
            )

    if new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status transition: {old_status.value} -> {new_status.value}"
        )

    order.status = new_status
    db.commit()

    # Update Redis cache
    cache_order_status(request.order_id, new_status.value)

    # Publish status update (in background)
    background_tasks.add_task(publish_order_event, {
        "order_id": request.order_id,
        "user_id":  order.user_id,
        "status":   new_status.value,
        "total":    order.total_amount
    })

    return {
        "message":  "Order status updated!",
        "order_id": request.order_id,
        "status":   new_status.value
    }
