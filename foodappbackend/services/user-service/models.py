from sqlalchemy import Column, String, Boolean, Text, DateTime
from sqlalchemy.sql import func
import uuid
from database import Base

class User(Base):
    __tablename__ = "users"

    user_id    = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name       = Column(String(100), nullable=False)
    email      = Column(String(255), unique=True, nullable=False)
    phone      = Column(String(15), unique=True, nullable=False)
    password   = Column(String(255), nullable=True)
    address    = Column(Text, nullable=True)
    role       = Column(String(32), nullable=False, default="customer", server_default="customer")
    is_active  = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
