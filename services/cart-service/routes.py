import sys
sys.path.insert(0, "/Users/rahul/foodapp/services/cart-service")
sys.path.insert(1, "/Users/rahul/foodapp")

from fastapi import APIRouter, HTTPException
from shared.utils.redis_client import (
    add_to_cart,
    remove_from_cart,
    update_cart_quantity,
    get_cart,
    clear_cart,
    get_cart_ttl
)
from schemas import AddItemRequest, UpdateQuantityRequest, RemoveItemRequest

router = APIRouter()


@router.post("/cart/add")
def add_item(request: AddItemRequest):
    """Add item to cart"""
    try:
        cart = add_to_cart(request.user_id, {
            "item_id":  request.item_id,
            "name":     request.name,
            "price":    request.price,
            "quantity": request.quantity,
            "is_veg":   request.is_veg
        })
        return {
            "message": f"Added {request.name} to cart!",
            "cart":    cart
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cart/{user_id}")
def view_cart(user_id: str):
    """View cart for a user"""
    try:
        cart = get_cart(user_id)
        ttl  = get_cart_ttl(user_id)
        return {
            "user_id":    user_id,
            "cart":       cart,
            "expires_in": ttl
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/cart/update")
def update_quantity(request: UpdateQuantityRequest):
    """Update item quantity in cart"""
    try:
        cart = update_cart_quantity(
            request.user_id,
            request.item_id,
            request.quantity
        )
        return {
            "message": "Cart updated!",
            "cart":    cart
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/cart/remove")
def remove_item(request: RemoveItemRequest):
    """Remove item from cart"""
    try:
        cart = remove_from_cart(request.user_id, request.item_id)
        return {
            "message": "Item removed!",
            "cart":    cart
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/cart/{user_id}/clear")
def clear_user_cart(user_id: str):
    """Clear entire cart"""
    try:
        clear_cart(user_id)
        return {"message": "Cart cleared!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
