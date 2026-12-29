import os
import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt


JWT_SECRET = os.environ.get("JWT_SECRET")
if not JWT_SECRET:
    if os.environ.get("ENVIRONMENT", "development").lower() == "production":
        raise RuntimeError("JWT_SECRET environment variable must be set in production")
    JWT_SECRET = "dev-only-change-me"
    print("WARNING: Using insecure dev JWT_SECRET. Set JWT_SECRET env var in production.")

JWT_ALGORITHM = "HS256"
JWT_EXPIRY    = 24


def hash_password(password: str) -> str:
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')


def verify_password(plain: str, hashed: Optional[str]) -> bool:
    if not hashed:
        return False
    return bcrypt.checkpw(
        plain.encode('utf-8'),
        hashed.encode('utf-8')
    )


VALID_ROLES = ("customer", "delivery_partner", "support_admin")


def create_access_token(user_id: str, email: str, role: str = "customer") -> str:
    safe_role = role if role in VALID_ROLES else "customer"
    payload = {
        "user_id": str(user_id),
        "email":   email,
        "role":    safe_role,
        "exp":     datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM]
        )
        return payload
    except JWTError:
        return None


def save_user_session(user_id: str, user_data: dict):
    try:
        from shared.utils.redis_client import save_session
        save_session(user_id, user_data)
    except Exception as e:
        # Redis failure should not break login
        print(f"Warning: Could not save session to Redis: {e}")


def get_user_session(user_id: str):
    try:
        from shared.utils.redis_client import get_session
        return get_session(user_id)
    except Exception as e:
        print(f"Warning: Could not get session from Redis: {e}")
        return None


def remove_user_session(user_id: str):
    try:
        from shared.utils.redis_client import delete_session
        delete_session(user_id)
    except Exception as e:
        print(f"Warning: Could not delete session from Redis: {e}")
