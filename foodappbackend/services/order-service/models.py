import uuid
import enum
from sqlalchemy import Column, String, Float, DateTime, Enum, JSON
from sqlalchemy.sql import func
from database import Base

class OrderStatus(str, enum.Enum):
    PLACED      = "PLACED"
    CONFIRMED   = "CONFIRMED"
    PREPARING   = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED   = "DELIVERED"
    CANCELLED   = "CANCELLED"

class Order(Base):
    __tablename__ = "orders"

    order_id       = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id        = Column(String, nullable=False)
    items          = Column(JSON, nullable=False)
    total_amount   = Column(Float, nullable=False)
    status         = Column(Enum(OrderStatus), default=OrderStatus.PLACED)
    delivery_address = Column(String, nullable=True)
    created_at     = Column(DateTime, server_default=func.now())
    updated_at     = Column(DateTime, onupdate=func.now())


class OrderIdempotencyKey(Base):
    """Stores X-Idempotency-Key results so retried order placements never duplicate."""

    __tablename__ = "order_idempotency_keys"

    idempotency_key  = Column(String(128), primary_key=True)
    user_id          = Column(String, nullable=False, index=True)
    order_id         = Column(String, nullable=False)
    response_payload = Column(JSON, nullable=False)
    created_at       = Column(DateTime, server_default=func.now())
