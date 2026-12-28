from langchain_core.tools import tool

from app.tools.backend_client import backend_request, get_tool_user


@tool
async def get_cart() -> dict:
    """View the currently logged-in customer's cart items and total."""
    user = get_tool_user()
    return await backend_request("GET", f"/api/cart/{user.user_id}")


@tool
async def add_to_cart(item_id: str, quantity: int = 1) -> dict:
    """
    Add a menu item to the customer's cart.
    NEVER accepts price or name from the LLM — always fetches authoritative
    live price, name, is_veg, and availability from menu-service first.
    """
    if quantity <= 0:
        return {"error": True, "detail": "Quantity must be at least 1."}

    clean_item_id = item_id.strip()
    item = await backend_request("GET", f"/api/menu/item/{clean_item_id}")
    if item.get("error"):
        return item

    if not item.get("is_available", False):
        return {
            "added": False,
            "item_id": clean_item_id,
            "reason": f"{item.get('name', 'This item')} is currently out of stock.",
        }

    user = get_tool_user()
    return await backend_request(
        "POST",
        "/api/cart/add",
        json_body={
            "user_id": user.user_id,
            "item_id": str(item["item_id"]),
            "name": str(item["name"]),
            "price": float(item["price"]),
            "quantity": quantity,
            "is_veg": bool(item.get("is_veg", True)),
        },
    )


@tool
async def update_cart_item(item_id: str, quantity: int) -> dict:
    """Update quantity for an item already in the customer's cart (0 removes it)."""
    if quantity < 0:
        return {"error": True, "detail": "Quantity cannot be negative."}

    user = get_tool_user()
    return await backend_request(
        "PUT",
        "/api/cart/update",
        json_body={
            "user_id": user.user_id,
            "item_id": item_id.strip(),
            "quantity": quantity,
        },
    )


@tool
async def remove_cart_item(item_id: str) -> dict:
    """Remove an item from the customer's cart."""
    user = get_tool_user()
    return await backend_request(
        "DELETE",
        "/api/cart/remove",
        json_body={
            "user_id": user.user_id,
            "item_id": item_id.strip(),
        },
    )


CART_TOOLS = [get_cart, add_to_cart, update_cart_item, remove_cart_item]