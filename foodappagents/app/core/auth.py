from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from jose import JWTError, jwt

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class AuthUser:
    """Verified caller identity extracted strictly from the JWT."""

    user_id: str
    email: str
    token: str  # Forwarded to nginx-gateway when tools call backend services
    role: str = "customer"


def decode_token(token: str) -> AuthUser:
    """Validate a raw JWT string and return an AuthUser."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError:
        logger.warning("jwt_verification_failed")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user_id = payload.get("user_id")
    if not user_id:
        logger.warning("jwt_missing_user_id")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    return AuthUser(
        user_id=str(user_id),
        email=str(payload.get("email", "")),
        token=token,
        role=str(payload.get("role", "customer")),
    )


def get_current_user(authorization: Optional[str] = Header(None)) -> AuthUser:
    """FastAPI dependency: extracts and verifies `Authorization: Bearer <token>`."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return decode_token(token)


def require_role(*allowed_roles: str):
    """FastAPI dependency factory enforcing RBAC role claims from the verified JWT."""

    def _checker(user: AuthUser = Depends(get_current_user)) -> AuthUser:
        if user.role not in allowed_roles:
            logger.warning("rbac_access_denied", extra={"role": user.role, "allowed": allowed_roles})
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(allowed_roles)}",
            )
        return user

    return _checker