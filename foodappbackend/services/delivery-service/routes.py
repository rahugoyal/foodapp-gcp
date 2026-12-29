from pathlib import Path
import sys

SERVICE_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVICE_DIR.parent.parent
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(1, str(ROOT_DIR))

import os
import json
import uuid
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from dotenv import load_dotenv
from database import get_db
from models import Delivery, DeliveryAgent
from schemas import AssignDeliveryRequest, UpdateLocationRequest, UpdateStatusRequest

load_dotenv()

router = APIRouter()

PROJECT_ID  = os.getenv("PROJECT_ID", "foodapp-demo-2025")
ORDER_TOPIC = os.getenv("ORDER_TOPIC", "order-notifications")
EVENT_BUS   = os.getenv("EVENT_BUS", "log").lower()


def publish_event(data: dict):
    if EVENT_BUS == "pubsub":
        try:
            from google.cloud import pubsub_v1
            publisher  = pubsub_v1.PublisherClient()
            topic_path = publisher.topic_path(PROJECT_ID, ORDER_TOPIC)
            publisher.publish(topic_path, json.dumps(data).encode("utf-8"))
            print(f"Published to Pub/Sub: {data}")
        except Exception as e:
            print(f"Pub/Sub error: {e}")
    else:
        print(f"[EVENT:{EVENT_BUS}] {ORDER_TOPIC}: {json.dumps(data)}")


STAFF_ROLES = {"delivery_partner", "support_admin"}


def _require_staff(x_user_role: Optional[str]):
    if (x_user_role or "customer").lower() not in STAFF_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: requires delivery_partner or support_admin role",
        )


def get_user_id_for_order(order_id: str, db: Session) -> str:
    """Get user_id from orders table"""
    try:
        result = db.execute(
            text("SELECT user_id FROM orders WHERE order_id = :order_id"),
            {"order_id": order_id}
        ).first()
        return str(result[0]) if result else None
    except Exception as e:
        print(f"Error getting user_id: {e}")
        return None


@router.post("/delivery/assign")
def assign_delivery(
    req: AssignDeliveryRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    x_user_role: Optional[str] = Header(None),
):
    """Assign an available delivery agent to an order atomically"""
    _require_staff(x_user_role)

    existing = db.query(Delivery).filter(
        Delivery.order_id == req.order_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Delivery already assigned for this order")

    agent = db.query(DeliveryAgent).filter(
        DeliveryAgent.is_available == "true"
    ).with_for_update(skip_locked=True).first()

    agent_id   = agent.agent_id if agent else None
    agent_name = agent.name     if agent else "Unassigned"

    if agent:
        agent.is_available = "false"

    delivery_id = f"DEL-{uuid.uuid4().hex[:8].upper()}"
    delivery = Delivery(
        delivery_id      = delivery_id,
        order_id         = req.order_id,
        agent_id         = agent_id,
        status           = "PREPARING",
        estimated_time   = "30 minutes",
        current_location = "Restaurant"
    )
    db.add(delivery)
    db.commit()
    db.refresh(delivery)

    # Get user_id for WebSocket push
    user_id = get_user_id_for_order(req.order_id, db)

    background_tasks.add_task(publish_event, {
        "order_id":   req.order_id,
        "user_id":    user_id,
        "status":     "PREPARING",
        "agent_name": agent_name,
        "message":    f"Your order is being prepared! Agent: {agent_name}"
    })

    return {
        "message":        "Delivery assigned!",
        "delivery_id":    delivery_id,
        "order_id":       req.order_id,
        "agent_name":     agent_name,
        "status":         "PREPARING",
        "estimated_time": "30 minutes"
    }


@router.put("/delivery/status")
def update_status(
    req: UpdateStatusRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    x_user_role: Optional[str] = Header(None),
):
    """Update delivery status"""
    _require_staff(x_user_role)

    delivery = db.query(Delivery).filter(
        Delivery.delivery_id == req.delivery_id
    ).first()
    if not delivery:
        raise HTTPException(status_code=404, detail="Delivery not found")

    valid_statuses = ["PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"]
    if req.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Choose from: {valid_statuses}"
        )

    delivery.status = req.status

    if req.status in {"DELIVERED", "CANCELLED"} and delivery.agent_id:
        agent = db.query(DeliveryAgent).filter(
            DeliveryAgent.agent_id == delivery.agent_id
        ).first()
        if agent:
            agent.is_available = "true"

    db.commit()
    db.refresh(delivery)

    # Get user_id for WebSocket push
    user_id = get_user_id_for_order(delivery.order_id, db)

    background_tasks.add_task(publish_event, {
        "order_id": delivery.order_id,
        "user_id":  user_id,
        "status":   req.status,
        "message":  f"Order status updated to: {req.status}"
    })

    return {
        "message":     "Status updated!",
        "delivery_id": delivery.delivery_id,
        "order_id":    delivery.order_id,
        "status":      delivery.status
    }


@router.put("/delivery/location")
def update_location(
    req: UpdateLocationRequest,
    db: Session = Depends(get_db),
    x_user_role: Optional[str] = Header(None),
):
    """Update delivery agent current location"""
    _require_staff(x_user_role)

    delivery = db.query(Delivery).filter(
        Delivery.delivery_id == req.delivery_id
    ).first()
    if not delivery:
        raise HTTPException(status_code=404, detail="Delivery not found")

    delivery.current_location = req.current_location
    if req.estimated_time:
        delivery.estimated_time = req.estimated_time
    db.commit()

    return {
        "message":          "Location updated!",
        "delivery_id":      delivery.delivery_id,
        "current_location": delivery.current_location,
        "estimated_time":   delivery.estimated_time
    }


@router.get("/delivery/order/{order_id}")
def get_delivery_by_order(
    order_id: str,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None),
    x_user_role: Optional[str] = Header(None),
):
    """Get delivery details for an order"""
    if (x_user_role or "customer").lower() not in STAFF_ROLES:
        owner_id = get_user_id_for_order(order_id, db)
        if x_user_id and owner_id and x_user_id != owner_id:
            raise HTTPException(status_code=403, detail="Forbidden: not your order")

    delivery = db.query(Delivery).filter(
        Delivery.order_id == order_id
    ).first()
    if not delivery:
        raise HTTPException(status_code=404, detail="No delivery found for this order")

    agent = None
    if delivery.agent_id:
        agent = db.query(DeliveryAgent).filter(
            DeliveryAgent.agent_id == delivery.agent_id
        ).first()

    return {
        "delivery_id":      delivery.delivery_id,
        "order_id":         delivery.order_id,
        "status":           delivery.status,
        "agent_name":       agent.name  if agent else "Unassigned",
        "agent_phone":      agent.phone if agent else None,
        "current_location": delivery.current_location,
        "estimated_time":   delivery.estimated_time,
        "created_at":       str(delivery.created_at)
    }


@router.get("/delivery/agents")
def get_agents(
    db: Session = Depends(get_db),
    x_user_role: Optional[str] = Header(None),
):
    """Get all delivery agents and their availability"""
    _require_staff(x_user_role)

    agents = db.query(DeliveryAgent).all()
    return {
        "total": len(agents),
        "agents": [{
            "agent_id":     a.agent_id,
            "name":         a.name,
            "phone":        a.phone,
            "is_available": a.is_available
        } for a in agents]
    }
