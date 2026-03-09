from pydantic import BaseModel
from typing import Optional

class PlaceOrderRequest(BaseModel):
    user_id:          str
    delivery_address: Optional[str] = "Default Address"

class UpdateOrderStatus(BaseModel):
    order_id: str
    status:   str
