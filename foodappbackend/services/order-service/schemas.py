from pydantic import BaseModel, Field
from typing import Optional
from models import OrderStatus

class PlaceOrderRequest(BaseModel):
    user_id:          str
    delivery_address: Optional[str] = Field(default="Default Address", min_length=1)

class UpdateOrderStatus(BaseModel):
    order_id: str
    status:   OrderStatus
