from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


# ─── Auth Schemas ───────────────────────────────────────────────
class UserRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6)
    phone: str = Field(..., min_length=10, max_length=15)
    role: str = Field(default="customer", pattern="^(customer|delivery_partner|admin)$")


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    role: str
    name: str


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Food Schemas ───────────────────────────────────────────────
class CategoryResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    image_url: Optional[str] = None

    class Config:
        from_attributes = True


class FoodItemResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    price: float
    image_url: Optional[str] = None
    category_id: int
    category_name: Optional[str] = None
    is_available: bool = True
    is_veg: bool = False
    rating: float = 0.0

    class Config:
        from_attributes = True


class FoodItemCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    price: float = Field(..., gt=0)
    image_url: Optional[str] = None
    category_id: int
    is_veg: bool = False


# ─── Order Schemas ──────────────────────────────────────────────
class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PREPARING = "preparing"
    READY = "ready"
    PICKED_UP = "picked_up"
    ON_THE_WAY = "on_the_way"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class CartItemRequest(BaseModel):
    food_item_id: int
    quantity: int = Field(..., ge=1)


class CartItemResponse(BaseModel):
    id: int
    food_item_id: int
    food_item_name: str
    food_item_price: float
    food_item_image_url: Optional[str] = None
    quantity: int
    subtotal: float

    class Config:
        from_attributes = True


class CartResponse(BaseModel):
    items: List[CartItemResponse]
    total: float


class OrderItemResponse(BaseModel):
    food_item_id: int
    food_item_name: str
    quantity: int
    price: float
    subtotal: float

    class Config:
        from_attributes = True


class PlaceOrderRequest(BaseModel):
    delivery_address: str = Field(..., min_length=5)
    delivery_lat: Optional[float] = None
    delivery_lng: Optional[float] = None
    payment_method: str = Field(default="card", pattern="^(card|upi|cash)$")


class OrderResponse(BaseModel):
    id: int
    user_id: int
    status: OrderStatus
    total_amount: float
    delivery_address: str
    delivery_lat: Optional[float] = None
    delivery_lng: Optional[float] = None
    payment_method: str
    payment_status: str
    items: List[OrderItemResponse] = []
    delivery_partner_id: Optional[int] = None
    delivery_partner_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ─── Payment Schemas ────────────────────────────────────────────
class PaymentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"


class PaymentInitRequest(BaseModel):
    order_id: int
    payment_method: str = Field(default="card", pattern="^(card|upi|cash)$")


class PaymentInitResponse(BaseModel):
    payment_id: int
    order_id: int
    amount: float
    payment_method: str
    status: PaymentStatus
    transaction_id: Optional[str] = None
    gateway_url: Optional[str] = None


class PaymentConfirmRequest(BaseModel):
    payment_id: int
    transaction_id: str


class PaymentResponse(BaseModel):
    id: int
    order_id: int
    amount: float
    payment_method: str
    status: PaymentStatus
    transaction_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Delivery Schemas ───────────────────────────────────────────
class DeliveryStatus(str, Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    PICKING_UP = "picking_up"
    ON_THE_WAY = "on_the_way"
    DELIVERED = "delivered"


class DeliveryPartnerResponse(BaseModel):
    id: int
    user_id: int
    name: str
    phone: str
    status: DeliveryStatus
    current_lat: Optional[float] = None
    current_lng: Optional[float] = None
    rating: float = 0.0
    total_deliveries: int = 0

    class Config:
        from_attributes = True


class DeliveryLocationUpdate(BaseModel):
    lat: float
    lng: float


class DeliveryAssignment(BaseModel):
    order_id: int
    delivery_partner_id: int


# ─── WebSocket Schemas ──────────────────────────────────────────
class WSMessage(BaseModel):
    event: str
    data: dict
