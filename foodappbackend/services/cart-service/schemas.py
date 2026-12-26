from pydantic import BaseModel, Field

class AddItemRequest(BaseModel):
    user_id:  str
    item_id:  str
    name:     str = Field(min_length=1, max_length=200)
    price:    float = Field(gt=0)
    quantity: int = Field(default=1, gt=0)
    is_veg:   bool = True

class UpdateQuantityRequest(BaseModel):
    user_id:  str
    item_id:  str
    quantity: int = Field(ge=0)

class RemoveItemRequest(BaseModel):
    user_id: str
    item_id: str
