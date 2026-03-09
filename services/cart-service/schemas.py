from pydantic import BaseModel
from typing import Optional

class AddItemRequest(BaseModel):
    user_id:  str
    item_id:  str
    name:     str
    price:    float
    quantity: int = 1
    is_veg:   bool = True

class UpdateQuantityRequest(BaseModel):
    user_id:  str
    item_id:  str
    quantity: int

class RemoveItemRequest(BaseModel):
    user_id: str
    item_id: str
