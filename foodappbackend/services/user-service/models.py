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
    fcm_token  = Column(String(512), nullable=True)
    is_active  = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class UserPreference(Base):
    """Consented, editable, deletable long-term food preferences (Design Doc §8)."""

    __tablename__ = "user_preferences"

    user_id           = Column(String, primary_key=True)
    dietary_type      = Column(String(32), nullable=True)   # veg, non_veg, vegan, jain
    allergens         = Column(Text, nullable=True)         # comma-separated (e.g. peanuts,dairy)
    favorite_cuisines = Column(Text, nullable=True)         # comma-separated (e.g. biryani,south_indian)
    spice_level       = Column(String(16), nullable=True)   # mild, medium, spicy
    budget_inr        = Column(String(16), nullable=True)   # optional typical meal budget
    consent_given     = Column(Boolean, default=True, nullable=False)
    updated_at        = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
