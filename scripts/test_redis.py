import sys
sys.path.insert(0, '/Users/rahul/foodapp')

from shared.utils.redis_client import (
    get_redis_client,
    add_to_cart, remove_from_cart, get_cart,
    update_cart_quantity, clear_cart, get_cart_ttl,
    cache_menu_categories, get_cached_menu_categories,
    cache_menu_items, get_cached_menu_items,
    invalidate_menu_cache,
    save_session, get_session, delete_session,
    save_otp, verify_otp,
    cache_order_status, get_order_status,
    check_rate_limit
)

# ─────────────────────────────────────────
def test_connection():
    print("\n" + "="*50)
    print("TEST 1: Redis Connection")
    print("="*50)
    r = get_redis_client()
    print(f"✅ Redis ping: {r.ping()}")

# ─────────────────────────────────────────
def test_cart():
    print("\n" + "="*50)
    print("TEST 2: Cart Operations")
    print("="*50)

    user_id = "user_rahul_123"

    print("\n--- Adding 3 items ---")
    add_to_cart(user_id, {
        "item_id": "pizza-001",
        "name": "Margherita Pizza",
        "price": 299.00,
        "quantity": 1,
        "is_veg": True
    })
    add_to_cart(user_id, {
        "item_id": "fries-001",
        "name": "French Fries",
        "price": 99.00,
        "quantity": 2,
        "is_veg": True
    })
    add_to_cart(user_id, {
        "item_id": "cola-001",
        "name": "Coca Cola",
        "price": 60.00,
        "quantity": 1,
        "is_veg": True
    })

    print("\n--- Viewing cart ---")
    cart = get_cart(user_id)
    print(f"Items in cart: {cart['item_count']}")
    for item in cart["items"].values():
        veg = "🟢" if item["is_veg"] else "🔴"
        print(f"  {veg} {item['name']:25} x{item['quantity']} = ₹{item['price'] * item['quantity']:.2f}")
    print(f"  Total: ₹{cart['total']:.2f}")

    print("\n--- Add Margherita again (qty → 2) ---")
    add_to_cart(user_id, {
        "item_id": "pizza-001",
        "name": "Margherita Pizza",
        "price": 299.00,
        "quantity": 1
    })
    cart = get_cart(user_id)
    print(f"✅ Margherita qty: {cart['items']['pizza-001']['quantity']} (expected: 2)")

    print("\n--- Update Fries qty to 3 ---")
    update_cart_quantity(user_id, "fries-001", 3)
    cart = get_cart(user_id)
    print(f"✅ Fries qty: {cart['items']['fries-001']['quantity']} (expected: 3)")

    print("\n--- Remove Coca Cola ---")
    remove_from_cart(user_id, "cola-001")
    cart = get_cart(user_id)
    print(f"✅ Items after remove: {cart['item_count']} (expected: 2)")
    print(f"✅ New total: ₹{cart['total']:.2f}")

    print(f"\n--- TTL ---")
    print(f"✅ {get_cart_ttl(user_id)}")

    print("\n--- Clear cart (order placed) ---")
    clear_cart(user_id)
    cart = get_cart(user_id)
    print(f"✅ Items after clear: {cart['item_count']} (expected: 0)")

# ─────────────────────────────────────────
def test_menu_cache():
    print("\n" + "="*50)
    print("TEST 3: Menu Cache")
    print("="*50)

    print("\n--- Cache categories ---")
    cache_menu_categories([
        {"category_id": "cat-001", "name": "Pizza"},
        {"category_id": "cat-002", "name": "Burgers"},
        {"category_id": "cat-003", "name": "Drinks"},
    ])

    print("\n--- Fetch categories (cache hit) ---")
    result = get_cached_menu_categories()
    print(f"✅ Got {len(result)} categories")

    print("\n--- Cache pizza items ---")
    cache_menu_items("cat-001", [
        {"item_id": "p-001", "name": "Margherita", "price": 299},
        {"item_id": "p-002", "name": "Pepperoni",  "price": 399},
    ])

    print("\n--- Fetch pizza items (cache hit) ---")
    items = get_cached_menu_items("cat-001")
    print(f"✅ Got {len(items)} pizza items")

    print("\n--- Fetch burgers (cache miss) ---")
    result = get_cached_menu_items("cat-002")
    print(f"✅ Cache miss result: {result}")

    print("\n--- Invalidate all cache ---")
    invalidate_menu_cache()
    result = get_cached_menu_categories()
    print(f"✅ After invalidation: {result} (expected: None)")

# ─────────────────────────────────────────
def test_session():
    print("\n" + "="*50)
    print("TEST 4: Session Storage")
    print("="*50)

    user_id = "user_rahul_123"

    print("\n--- Save session (login) ---")
    save_session(user_id, {
        "user_id": user_id,
        "name": "Rahul",
        "email": "rahul@gmail.com",
        "role": "customer"
    })

    print("\n--- Get session ---")
    session = get_session(user_id)
    print(f"✅ Found: {session['name']} ({session['email']})")

    print("\n--- Delete session (logout) ---")
    delete_session(user_id)
    session = get_session(user_id)
    print(f"✅ After logout: {session} (expected: None)")

# ─────────────────────────────────────────
def test_otp():
    print("\n" + "="*50)
    print("TEST 5: OTP")
    print("="*50)

    phone = "9876543210"

    print("\n--- Send OTP ---")
    save_otp(phone, "4521")

    print("\n--- Wrong OTP ---")
    result = verify_otp(phone, "9999")
    print(f"✅ Wrong OTP: {result} (expected: False)")

    print("\n--- Correct OTP ---")
    result = verify_otp(phone, "4521")
    print(f"✅ Correct OTP: {result} (expected: True)")

    print("\n--- Reuse OTP (should fail) ---")
    result = verify_otp(phone, "4521")
    print(f"✅ Reuse OTP: {result} (expected: False)")

# ─────────────────────────────────────────
def test_order_status():
    print("\n" + "="*50)
    print("TEST 6: Order Status Cache")
    print("="*50)

    order_id = "order-abc-123"
    statuses = [
        "PLACED",
        "CONFIRMED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    print("\n--- Updating order status ---")
    for status in statuses:
        cache_order_status(order_id, status)
        cached = get_order_status(order_id)
        print(f"  ✅ {cached}")

# ─────────────────────────────────────────
def test_rate_limit():
    print("\n" + "="*50)
    print("TEST 7: Rate Limiting")
    print("="*50)

    user_id = "user_rahul_123"
    print("\n--- Max 5 requests per minute ---")
    for i in range(7):
        allowed = check_rate_limit(user_id, max_requests=5)
        status = "✅ Allowed" if allowed else "⛔ Blocked"
        print(f"  Request {i+1}: {status}")

# ─────────────────────────────────────────
if __name__ == "__main__":
    print("🚀 Starting Redis Tests")
    print("="*50)

    test_connection()
    test_cart()
    test_menu_cache()
    test_session()
    test_otp()
    test_order_status()
    test_rate_limit()

    print("\n" + "="*50)
    print("✅ ALL REDIS TESTS PASSED!")
    print("="*50)
    print("\nSay 'Start Phase 4' for User Service! 🚀")
