from sqlalchemy import Column, String, Integer, Float, Boolean, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
import uuid
from database import Base


class MenuCategory(Base):
    __tablename__ = "menu_categories"

    category_id  = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name         = Column(String(100), nullable=False)
    description  = Column(Text)
    image_url    = Column(String(500))
    is_active    = Column(Boolean, default=True)
    display_order = Column(Integer, default=0)


class MenuItem(Base):
    __tablename__ = "menu_items"

    item_id      = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category_id  = Column(UUID(as_uuid=True), ForeignKey("menu_categories.category_id"))
    name         = Column(String(200), nullable=False)
    description  = Column(Text)
    price        = Column(Float, nullable=False)
    image_url    = Column(String(500))
    is_veg       = Column(Boolean, default=True)
    is_available = Column(Boolean, default=True)
    rating       = Column(Float, default=0.0)
    prep_time    = Column(Integer, default=15)
