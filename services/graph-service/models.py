from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class UserNode(BaseModel):
    user_id: str
    name: str
    email: str

class ItemNode(BaseModel):
    item_id: str
    name: str
    price: float
    is_veg: bool
    category_id: str
    category_name: str

class OrderEvent(BaseModel):
    order_id: str
    user_id: str
    items: List[dict]
    total_amount: float
    status: str
    delivery_address: str
    created_at: str

class StatusTransitionEvent(BaseModel):
    order_id: str
    from_status: str
    to_status: str
    triggered_by: str = "system"
    at: str

class RecommendationResponse(BaseModel):
    user_id: str
    recommended_items: List[dict]
    reason: str

class DecisionTrace(BaseModel):
    order_id: str
    trace: List[dict]
