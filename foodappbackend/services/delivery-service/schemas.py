from pydantic import BaseModel
from typing import Optional

class AssignDeliveryRequest(BaseModel):
    order_id: str

class UpdateLocationRequest(BaseModel):
    delivery_id:      str
    current_location: str
    estimated_time:   Optional[str] = None

class UpdateStatusRequest(BaseModel):
    delivery_id: str
    status:      str
