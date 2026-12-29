import redis
import json
import os
import time

_redis_pool = None
_redis_client = None


def get_redis_client():
    """Return a shared Redis client backed by a module-level ConnectionPool."""
    global _redis_pool, _redis_client
    if _redis_client is None:
        host = os.environ.get("REDIS_HOST", "localhost")
        port = int(os.environ.get("REDIS_PORT", 6379))
        password = os.environ.get("REDIS_PASSWORD") or None
        use_ssl = os.environ.get("REDIS_SSL", "false").lower() == "true"
        print(f"Redis pool initialized for {host}:{port} ssl={use_ssl}")
        _redis_pool = redis.ConnectionPool(
            host=host,
            port=port,
            db=0,
            password=password,
            connection_class=redis.SSLConnection if use_ssl else redis.Connection,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
            max_connections=20,
        )
        _redis_client = redis.Redis(connection_pool=_redis_pool)
    return _redis_client


def _recalculate_total(cart: dict) -> float:
    return sum(i["price"] * i["quantity"] for i in cart["items"].values())


def add_to_cart(user_id, item):
    r = get_redis_client()
    cart_key = f"cart:{user_id}"
    existing = r.get(cart_key)
    cart = json.loads(existing) if existing else {"items": {}, "total": 0}
    item_id = item["item_id"]
    qty = item.get("quantity", 1)
    if qty <= 0:
        raise ValueError("Quantity must be greater than zero")
    if item_id in cart["items"]:
        cart["items"][item_id]["quantity"] += qty
    else:
        cart["items"][item_id] = {
            "item_id": item_id,
            "name": item["name"],
            "price": item["price"],
            "quantity": qty,
            "is_veg": item.get("is_veg", True)
        }
    cart["total"] = _recalculate_total(cart)
    r.setex(cart_key, 7 * 24 * 60 * 60, json.dumps(cart))
    return cart


def remove_from_cart(user_id, item_id):
    r = get_redis_client()
    cart_key = f"cart:{user_id}"
    existing = r.get(cart_key)
    if not existing:
        return {"items": {}, "total": 0}
    cart = json.loads(existing)
    if item_id in cart["items"]:
        cart["items"].pop(item_id)
    cart["total"] = _recalculate_total(cart)
    r.setex(cart_key, 7 * 24 * 60 * 60, json.dumps(cart))
    return cart


def update_cart_quantity(user_id, item_id, quantity):
    r = get_redis_client()
    cart_key = f"cart:{user_id}"
    existing = r.get(cart_key)
    if not existing:
        return {"items": {}, "total": 0}
    cart = json.loads(existing)
    if item_id in cart["items"]:
        if quantity <= 0:
            cart["items"].pop(item_id)
        else:
            cart["items"][item_id]["quantity"] = quantity
    cart["total"] = _recalculate_total(cart)
    r.setex(cart_key, 7 * 24 * 60 * 60, json.dumps(cart))
    return cart


def get_cart(user_id):
    r = get_redis_client()
    existing = r.get(f"cart:{user_id}")
    if not existing:
        return {"items": {}, "total": 0, "item_count": 0}
    cart = json.loads(existing)
    cart["item_count"] = len(cart["items"])
    return cart


def clear_cart(user_id):
    r = get_redis_client()
    r.delete(f"cart:{user_id}")
    print(f"Cart cleared for {user_id}")


def get_cart_ttl(user_id):
    r = get_redis_client()
    ttl = r.ttl(f"cart:{user_id}")
    if ttl < 0:
        return "No active cart"
    days = ttl // (24 * 60 * 60)
    hours = (ttl % (24 * 60 * 60)) // 3600
    return f"Cart expires in {days} days {hours} hours"


def cache_menu_categories(categories):
    r = get_redis_client()
    r.setex("menu:categories", 3600, json.dumps(categories))
    print(f"Cached {len(categories)} categories")


def get_cached_menu_categories():
    r = get_redis_client()
    data = r.get("menu:categories")
    return json.loads(data) if data else None


def cache_menu_items(category_id, items):
    r = get_redis_client()
    r.setex(f"menu:items:{category_id}", 3600, json.dumps(items))
    print(f"Cached {len(items)} items")


def get_cached_menu_items(category_id):
    r = get_redis_client()
    data = r.get(f"menu:items:{category_id}")
    return json.loads(data) if data else None


def invalidate_menu_cache():
    r = get_redis_client()
    keys = list(r.scan_iter(match="menu:*"))
    if keys:
        r.delete(*keys)
        print(f"Cleared {len(keys)} cache keys")


def save_session(user_id, user_data):
    r = get_redis_client()
    r.setex(
        f"session:{user_id}",
        24 * 60 * 60,
        json.dumps(user_data)
    )
    print(f"Session saved: {user_id}")


def get_session(user_id):
    r = get_redis_client()
    data = r.get(f"session:{user_id}")
    return json.loads(data) if data else None


def delete_session(user_id):
    r = get_redis_client()
    r.delete(f"session:{user_id}")
    print(f"Session deleted: {user_id}")


def save_otp(phone, otp):
    r = get_redis_client()
    r.setex(f"otp:{phone}", 5 * 60, otp)
    print(f"OTP saved for {phone}")


def verify_otp(phone, otp):
    r = get_redis_client()
    stored = r.get(f"otp:{phone}")
    if not stored:
        return False
    if stored == otp:
        r.delete(f"otp:{phone}")
        return True
    return False


def cache_order_status(order_id, status):
    r = get_redis_client()
    r.setex(f"order:status:{order_id}", 24 * 60 * 60, status)


def get_order_status(order_id):
    r = get_redis_client()
    return r.get(f"order:status:{order_id}")


def check_rate_limit(user_id, max_requests=60):
    r = get_redis_client()
    minute = int(time.time() // 60)
    key = f"ratelimit:{user_id}:{minute}"
    count = r.incr(key)
    if count == 1 or r.ttl(key) == -1:
        r.expire(key, 60)
    return count <= max_requests
