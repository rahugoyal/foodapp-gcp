import os
import json
import redis
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

REDIS_HOST     = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT     = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")
REDIS_SSL      = os.getenv("REDIS_SSL", "false").lower() == "true"

def get_redis():
    return redis.Redis(
        host     = REDIS_HOST,
        port     = REDIS_PORT,
        password = REDIS_PASSWORD,
        ssl      = REDIS_SSL,
        decode_responses = True
    )

def get_lock_key(restaurant_id: str, table_id: str) -> str:
    return f"lock:restaurant:{restaurant_id}:table:{table_id}"

def get_booking_key(restaurant_id: str, table_id: str) -> str:
    return f"booking:restaurant:{restaurant_id}:table:{table_id}"

# ── CORE DISTRIBUTED LOCK ─────────────────────────────────

def acquire_lock(
    restaurant_id : str,
    table_id      : str,
    user_id       : str,
    duration_mins : int = 10
) -> dict:
    """
    Try to acquire lock using Redis SETNX
    Returns success/failure with reason
    """
    r       = get_redis()
    key     = get_lock_key(restaurant_id, table_id)
    ttl_secs = duration_mins * 60

    lock_data = json.dumps({
        "user_id":    user_id,
        "locked_at":  datetime.utcnow().isoformat(),
        "expires_at": duration_mins
    })

    # Check permanent booking first!
    book_key = get_booking_key(restaurant_id, table_id)
    if r.get(book_key):
        return {
            "success": False,
            "message": "Table is already permanently booked!",
            "locked_by": "booked",
            "expires_in": -1
        }

    # SETNX = SET if Not eXists
    # NX flag: only set if key doesn't exist
    # EX flag: set expiry in seconds
    success = r.set(key, lock_data, nx=True, ex=ttl_secs)

    if success:
        print(f"✅ Lock acquired: {key} by {user_id}")
        return {
            "success"     : True,
            "message"     : f"Table locked for {duration_mins} minutes!",
            "expires_in"  : ttl_secs,
            "lock_key"    : key
        }
    else:
        # Get who holds the lock
        existing = r.get(key)
        ttl      = r.ttl(key)
        existing_data = json.loads(existing) if existing else {}

        print(f"❌ Lock failed: {key} already held")
        return {
            "success"    : False,
            "message"    : "Table is already locked by another user",
            "locked_by"  : existing_data.get("user_id", "unknown"),
            "expires_in" : ttl
        }

def release_lock(
    restaurant_id : str,
    table_id      : str,
    user_id       : str
) -> dict:
    """
    Release lock only if held by this user
    Prevents user A from releasing user B's lock
    """
    r   = get_redis()
    key = get_lock_key(restaurant_id, table_id)

    existing = r.get(key)
    if not existing:
        return {"success": False, "message": "No lock exists"}

    existing_data = json.loads(existing)
    if existing_data.get("user_id") != user_id:
        return {
            "success": False,
            "message": "Cannot release lock held by another user"
        }

    r.delete(key)
    print(f"✅ Lock released: {key} by {user_id}")
    return {"success": True, "message": "Lock released"}

def confirm_booking(
    restaurant_id : str,
    table_id      : str,
    user_id       : str,
    booking_time  : str,
    guests        : int
) -> dict:
    """
    Convert lock to permanent booking
    1. Verify lock exists and belongs to user
    2. Create permanent booking
    3. Release lock
    """
    r        = get_redis()
    lock_key = get_lock_key(restaurant_id, table_id)
    book_key = get_booking_key(restaurant_id, table_id)

    # Verify lock
    existing = r.get(lock_key)
    if not existing:
        return {"success": False, "message": "Lock expired! Please reselect table"}

    existing_data = json.loads(existing)
    if existing_data.get("user_id") != user_id:
        return {"success": False, "message": "Lock belongs to another user"}

    # Create permanent booking (no TTL = permanent)
    booking_data = json.dumps({
        "user_id":      user_id,
        "booking_time": booking_time,
        "guests":       guests,
        "booked_at":    datetime.utcnow().isoformat(),
        "restaurant_id": restaurant_id,
        "table_id":     table_id
    })

    r.set(book_key, booking_data)  # No EX = permanent!

    # Release the lock
    r.delete(lock_key)

    print(f"✅ Booking confirmed: {book_key}")
    return {
        "success"      : True,
        "message"      : "Table booked successfully!",
        "booking_time" : booking_time,
        "table_id"     : table_id,
        "guests"       : guests
    }

def get_table_status(restaurant_id: str, table_id: str) -> dict:
    """Get current status of a table"""
    r        = get_redis()
    lock_key = get_lock_key(restaurant_id, table_id)
    book_key = get_booking_key(restaurant_id, table_id)

    # Check permanent booking first
    booking = r.get(book_key)
    if booking:
        data = json.loads(booking)
        return {
            "table_id" : table_id,
            "status"   : "booked",
            "booked_by": data.get("user_id"),
            "time"     : data.get("booking_time")
        }

    # Check temporary lock
    lock = r.get(lock_key)
    if lock:
        data = json.loads(lock)
        ttl  = r.ttl(lock_key)
        return {
            "table_id"  : table_id,
            "status"    : "locked",
            "locked_by" : data.get("user_id"),
            "expires_in": ttl
        }

    return {"table_id": table_id, "status": "available"}

def get_restaurant_availability(restaurant_id: str, total_tables: int = 10) -> list:
    """Get status of all tables in a restaurant"""
    return [
        get_table_status(restaurant_id, str(i))
        for i in range(1, total_tables + 1)
    ]
