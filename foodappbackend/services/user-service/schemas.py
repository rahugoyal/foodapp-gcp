"""
Pydantic Schemas
Define shape of API requests and responses
FastAPI uses these to validate data automatically
"""

from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime

import re


# ─────────────────────────────────────────
# REQUEST SCHEMAS (what client sends us)
# ─────────────────────────────────────────

class RegisterRequest(BaseModel):
    """Data needed to create new account"""
    name:     str
    email:    str
    phone:    str
    password: str
    address:  Optional[str] = None

    @field_validator("email")
    def validate_email(cls, v):
        v = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError("Invalid email address")
        return v

    @field_validator("phone")
    def validate_phone(cls, v):
        if not re.match(r"^[6-9]\d{9}$", v):
            raise ValueError("Invalid Indian phone number")
        return v

    @field_validator("password")
    def validate_password(cls, v):
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters")
        return v

    @field_validator("name")
    def validate_name(cls, v):
        if len(v.strip()) < 2:
            raise ValueError("Name must be at least 2 characters")
        return v.strip()


class LoginRequest(BaseModel):
    """Data needed to login"""
    email:    str
    password: str


class UpdateProfileRequest(BaseModel):
    """Data to update profile (all optional)"""
    name:    Optional[str] = None
    phone:   Optional[str] = None
    address: Optional[str] = None

    @field_validator("phone")
    def validate_phone(cls, v):
        if v is not None and not re.match(r"^[6-9]\d{9}$", v):
            raise ValueError("Invalid Indian phone number")
        return v

    @field_validator("name")
    def validate_name(cls, v):
        if v is not None and len(v.strip()) < 2:
            raise ValueError("Name must be at least 2 characters")
        return v.strip() if v is not None else v


# ─────────────────────────────────────────
# RESPONSE SCHEMAS (what we send back)
# ─────────────────────────────────────────

class UserResponse(BaseModel):
    """User data to return (never include password!)"""
    user_id:    str
    name:       str
    email:      str
    phone:      str
    address:    Optional[str]
    role:       str = "customer"
    is_active:  bool
    created_at: datetime

    class Config:
        from_attributes = True


class LoginResponse(BaseModel):
    """Response after successful login"""
    access_token: str
    token_type:   str = "bearer"
    user:         UserResponse


class MessageResponse(BaseModel):
    """Simple message response"""
    message: str
    success: bool = True


class FcmTokenRequest(BaseModel):
    fcm_token: str


class EarnPointsRequest(BaseModel):
    order_amount: float
    order_id: Optional[str] = None


class RedeemPointsRequest(BaseModel):
    points: int


class UserPreferenceRequest(BaseModel):
    """Editable long-term food preferences for the authenticated user."""
    dietary_type:      Optional[str] = None   # veg, non_veg, vegan, jain
    allergens:         Optional[str] = None
    favorite_cuisines: Optional[str] = None
    spice_level:       Optional[str] = None   # mild, medium, spicy
    budget_inr:        Optional[str] = None
    consent_given:     bool = True


class UserPreferenceResponse(BaseModel):
    user_id:           str
    dietary_type:      Optional[str] = None
    allergens:         Optional[str] = None
    favorite_cuisines: Optional[str] = None
    spice_level:       Optional[str] = None
    budget_inr:        Optional[str] = None
    consent_given:     bool = True
    updated_at:        Optional[datetime] = None

    class Config:
        from_attributes = True
