from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID


class CategoryResponse(BaseModel):
    category_id:   UUID
    name:          str
    description:   Optional[str]
    image_url:     Optional[str]
    is_active:     bool
    display_order: int

    class Config:
        from_attributes = True


class MenuItemResponse(BaseModel):
    item_id:      UUID
    category_id:  UUID
    name:         str
    description:  Optional[str]
    price:        float
    image_url:    Optional[str]
    is_veg:       bool
    is_available: bool
    rating:       float
    prep_time:    int

    class Config:
        from_attributes = True


class AddItemRequest(BaseModel):
    category_id:  UUID
    name:         str
    description:  Optional[str]
    price:        float
    image_url:    Optional[str]
    is_veg:       bool = True
    prep_time:    int  = 15


class UpdateItemRequest(BaseModel):
    name:         Optional[str]
    description:  Optional[str]
    price:        Optional[float]
    is_veg:       Optional[bool]
    is_available: Optional[bool]
    prep_time:    Optional[int]
