import hashlib
import json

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


def _cart_idempotency_key(user_id: str, items: dict | list, address: str) -> str:
    """Deterministic key from user + exact cart contents + address so retries never double-order."""
    canonical = json.dumps(
        {"user_id": user_id, "items": items, "address": address.strip().lower()},
        sort_keys=True,
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:20]
    return f"place:{user_id}:{digest}"


@tool
async def place_cart_order(
    delivery_address: str,
    confirmed: bool = False,
) -> dict:
    """Place an order from the customer's live cart with explicit confirmation & idempotency.

    Production AI safety pattern:
      1. ALWAYS call with confirmed=False first to fetch the authoritative live cart quote.
      2. Present items, total price (INR), and delivery address to the customer and ask for "Yes".
      3. ONLY after explicit customer confirmation, call with confirmed=True.
      4. Sends a deterministic X-Idempotency-Key so retries/timeouts never duplicate orders.
    """
    clean_address = delivery_address.strip()
    if len(clean_address) < 5:
        return {"error": True, "detail": "Please provide a valid delivery address."}

    user = get_tool_user()
    resp = await backend_request("GET", f"/api/cart/{user.user_id}")
    if resp.get("error"):
        return resp

    # cart-service wraps items/total inside {"cart": {"items": {...}, "total": ...}}
    cart_data = resp.get("cart") if isinstance(resp.get("cart"), dict) else resp
    raw_items = cart_data.get("items") or {}
    item_list = list(raw_items.values()) if isinstance(raw_items, dict) else list(raw_items)
    if not item_list:
        return {"placed": False, "reason": "Your cart is empty. Add items before placing an order."}

    total = float(cart_data.get("total", 0.0))
    summary = [
        f"{it.get('quantity', 1)}x {it.get('name', 'Item')} (₹{it.get('price', 0)})"
        for it in item_list
        if isinstance(it, dict)
    ]

    # Step 1: Hard confirmation gate — NEVER mutate without explicit user consent!
    if not confirmed:
        return {
            "status": "NEEDS_CONFIRMATION",
            "items": summary,
            "total_amount": total,
            "delivery_address": clean_address,
            "instruction": (
                "Ask the customer to explicitly confirm these items, total amount, "
                "and delivery address before calling place_cart_order with confirmed=True."
            ),
        }

    # Step 2: Authoritative idempotent order placement
    idem_key = _cart_idempotency_key(user.user_id, raw_items, clean_address)
    result = await backend_request(
        "POST",
        "/api/orders/place",
        json_body={
            "user_id": user.user_id,
            "delivery_address": clean_address,
        },
        idempotency_key=idem_key,
    )
    if result.get("error"):
        # Never hallucinate success on timeout or network error!
        return {
            "placed": False,
            "error": True,
            "error_code": result.get("error_code", "UNAVAILABLE"),
            "idempotency_key": idem_key,
            "detail": (
                "Could not confirm order placement due to a backend issue. "
                "Do NOT tell the user it succeeded; advise checking My Orders or retrying safely."
            ),
        }

    return {
        "placed": True,
        "replayed": bool(result.get("replayed", False)),
        "order_id": result.get("order_id"),
        "total_amount": result.get("total_amount", total),
        "status": result.get("status", "PLACED"),
        "items": summary,
    }


CART_TOOLS = [get_cart, add_to_cart, update_cart_item, remove_cart_item, place_cart_order]