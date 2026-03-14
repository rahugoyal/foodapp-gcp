import logging
from typing import List

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from shared.database import engine, get_db, Base
from shared.auth import get_current_user_id
from shared.schemas import (
    CartItemRequest,
    CartItemResponse,
    CartResponse,
    PlaceOrderRequest,
    OrderResponse,
    OrderItemResponse,
    OrderStatus,
)
from shared.pubsub import publish_event, TOPIC_ORDER_CREATED, TOPIC_ORDER_STATUS_UPDATED
from app.models import CartItem, Order, OrderItem

logger = logging.getLogger(__name__)

app = FastAPI(title="FoodieApp Order Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "order-service"}


# ─── Cart Endpoints ─────────────────────────────────────────────
@app.get("/cart", response_model=CartResponse)
def get_cart(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    items = db.query(CartItem).filter(CartItem.user_id == user_id).all()
    cart_items = []
    total = 0.0
    for item in items:
        subtotal = item.food_item_price * item.quantity
        total += subtotal
        cart_items.append(
            CartItemResponse(
                id=item.id,
                food_item_id=item.food_item_id,
                food_item_name=item.food_item_name,
                food_item_price=item.food_item_price,
                food_item_image_url=item.food_item_image_url,
                quantity=item.quantity,
                subtotal=subtotal,
            )
        )
    return CartResponse(items=cart_items, total=round(total, 2))


@app.post("/cart/add", response_model=CartItemResponse, status_code=status.HTTP_201_CREATED)
def add_to_cart(
    request: CartItemRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(CartItem)
        .filter(CartItem.user_id == user_id, CartItem.food_item_id == request.food_item_id)
        .first()
    )

    if existing:
        existing.quantity += request.quantity
        db.commit()
        db.refresh(existing)
        item = existing
    else:
        item = CartItem(
            user_id=user_id,
            food_item_id=request.food_item_id,
            food_item_name=f"Food Item #{request.food_item_id}",
            food_item_price=0.0,
            quantity=request.quantity,
        )
        db.add(item)
        db.commit()
        db.refresh(item)

    subtotal = item.food_item_price * item.quantity
    return CartItemResponse(
        id=item.id,
        food_item_id=item.food_item_id,
        food_item_name=item.food_item_name,
        food_item_price=item.food_item_price,
        food_item_image_url=item.food_item_image_url,
        quantity=item.quantity,
        subtotal=subtotal,
    )


@app.put("/cart/{item_id}", response_model=CartItemResponse)
def update_cart_item(
    item_id: int,
    request: CartItemRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    item = db.query(CartItem).filter(CartItem.id == item_id, CartItem.user_id == user_id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    item.quantity = request.quantity
    db.commit()
    db.refresh(item)

    subtotal = item.food_item_price * item.quantity
    return CartItemResponse(
        id=item.id,
        food_item_id=item.food_item_id,
        food_item_name=item.food_item_name,
        food_item_price=item.food_item_price,
        food_item_image_url=item.food_item_image_url,
        quantity=item.quantity,
        subtotal=subtotal,
    )


@app.delete("/cart/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_cart(
    item_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    item = db.query(CartItem).filter(CartItem.id == item_id, CartItem.user_id == user_id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    db.delete(item)
    db.commit()


@app.delete("/cart", status_code=status.HTTP_204_NO_CONTENT)
def clear_cart(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    db.query(CartItem).filter(CartItem.user_id == user_id).delete()
    db.commit()


# ─── Order Endpoints ────────────────────────────────────────────
@app.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def place_order(
    request: PlaceOrderRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    cart_items = db.query(CartItem).filter(CartItem.user_id == user_id).all()
    if not cart_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")

    total = sum(item.food_item_price * item.quantity for item in cart_items)

    order = Order(
        user_id=user_id,
        status=OrderStatus.PENDING,
        total_amount=round(total, 2),
        delivery_address=request.delivery_address,
        delivery_lat=request.delivery_lat,
        delivery_lng=request.delivery_lng,
        payment_method=request.payment_method,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    order_items = []
    for cart_item in cart_items:
        subtotal = cart_item.food_item_price * cart_item.quantity
        oi = OrderItem(
            order_id=order.id,
            food_item_id=cart_item.food_item_id,
            food_item_name=cart_item.food_item_name,
            quantity=cart_item.quantity,
            price=cart_item.food_item_price,
            subtotal=round(subtotal, 2),
        )
        db.add(oi)
        order_items.append(oi)

    db.query(CartItem).filter(CartItem.user_id == user_id).delete()
    db.commit()

    try:
        publish_event(
            TOPIC_ORDER_CREATED,
            {
                "order_id": order.id,
                "user_id": user_id,
                "total_amount": order.total_amount,
                "payment_method": order.payment_method,
                "delivery_address": order.delivery_address,
            },
        )
    except Exception as e:
        logger.warning(f"Failed to publish order created event: {e}")

    return _build_order_response(order, order_items)


@app.get("/orders", response_model=List[OrderResponse])
def get_orders(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    orders = db.query(Order).filter(Order.user_id == user_id).order_by(Order.created_at.desc()).all()
    return [_build_order_response(o, o.items) for o in orders]


@app.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return _build_order_response(order, order.items)


@app.put("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    new_status: str,
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    order.status = new_status
    db.commit()
    db.refresh(order)

    try:
        publish_event(
            TOPIC_ORDER_STATUS_UPDATED,
            {
                "order_id": order.id,
                "user_id": order.user_id,
                "status": new_status,
            },
        )
    except Exception as e:
        logger.warning(f"Failed to publish order status event: {e}")

    return {"order_id": order.id, "status": order.status}


def _build_order_response(order: Order, items: list) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        user_id=order.user_id,
        status=OrderStatus(order.status),
        total_amount=order.total_amount,
        delivery_address=order.delivery_address,
        delivery_lat=order.delivery_lat,
        delivery_lng=order.delivery_lng,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        items=[
            OrderItemResponse(
                food_item_id=i.food_item_id,
                food_item_name=i.food_item_name,
                quantity=i.quantity,
                price=i.price,
                subtotal=i.subtotal,
            )
            for i in items
        ],
        delivery_partner_id=order.delivery_partner_id,
        delivery_partner_name=order.delivery_partner_name,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )
