import uuid
from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.sql import func
from database import Base

class Delivery(Base):
    __tablename__ = "deliveries"

    delivery_id  = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id     = Column(String, nullable=False)
    agent_id     = Column(String, nullable=True)
    status       = Column(String, default="PREPARING")
    current_location = Column(String, nullable=True)
    estimated_time   = Column(String, nullable=True)
    created_at   = Column(DateTime, server_default=func.now())
    updated_at   = Column(DateTime, onupdate=func.now())

class DeliveryAgent(Base):
    __tablename__ = "delivery_agents"

    agent_id     = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name         = Column(String, nullable=False)
    phone        = Column(String, nullable=False)
    is_available = Column(String, default="true")
    created_at   = Column(DateTime, server_default=func.now())
