from pydantic import BaseModel, Field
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
    name:         str = Field(min_length=1, max_length=200)
    description:  Optional[str] = None
    price:        float = Field(gt=0)
    image_url:    Optional[str] = None
    is_veg:       bool = True
    prep_time:    int = Field(default=15, gt=0)


class UpdateItemRequest(BaseModel):
    name:         Optional[str] = Field(default=None, min_length=1, max_length=200)
    description:  Optional[str] = None
    price:        Optional[float] = Field(default=None, gt=0)
    is_veg:       Optional[bool] = None
    is_available: Optional[bool] = None
    prep_time:    Optional[int] = Field(default=None, gt=0)
