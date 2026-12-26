from pathlib import Path
import sys
import traceback
from typing import Optional

SERVICE_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVICE_DIR.parent.parent
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(1, str(ROOT_DIR))

from fastapi import APIRouter, Header, HTTPException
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


def _verify_user_access(requested_user_id: str, x_user_id: Optional[str]):
    if x_user_id and x_user_id != requested_user_id:
        raise HTTPException(status_code=403, detail="Forbidden: user mismatch")


@router.post("/cart/add")
def add_item(request: AddItemRequest, x_user_id: Optional[str] = Header(None)):
    """Add item to cart"""
    _verify_user_access(request.user_id, x_user_id)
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
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        print(f"ERROR: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/cart/{user_id}")
def view_cart(user_id: str, x_user_id: Optional[str] = Header(None)):
    """View cart for a user"""
    _verify_user_access(user_id, x_user_id)
    try:
        cart = get_cart(user_id)
        ttl  = get_cart_ttl(user_id)
        return {
            "user_id":    user_id,
            "cart":       cart,
            "expires_in": ttl
        }
    except Exception:
        print(f"ERROR: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/cart/update")
def update_quantity(request: UpdateQuantityRequest, x_user_id: Optional[str] = Header(None)):
    """Update item quantity in cart"""
    _verify_user_access(request.user_id, x_user_id)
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
    except Exception:
        print(f"ERROR: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/cart/remove")
def remove_item(request: RemoveItemRequest, x_user_id: Optional[str] = Header(None)):
    """Remove item from cart"""
    _verify_user_access(request.user_id, x_user_id)
    try:
        cart = remove_from_cart(request.user_id, request.item_id)
        return {
            "message": "Item removed!",
            "cart":    cart
        }
    except Exception:
        print(f"ERROR: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/cart/{user_id}/clear")
def clear_user_cart(user_id: str, x_user_id: Optional[str] = Header(None)):
    """Clear entire cart"""
    _verify_user_access(user_id, x_user_id)
    try:
        clear_cart(user_id)
        return {"message": "Cart cleared!"}
    except Exception:
        print(f"ERROR: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error")
