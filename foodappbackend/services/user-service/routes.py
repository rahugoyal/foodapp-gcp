from pathlib import Path
import sys

SERVICE_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVICE_DIR.parent.parent
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(1, str(ROOT_DIR))

"""
User Service API Routes
All endpoints for user management
"""

from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from typing import Optional
from database import get_db
from models import User, UserPreference
from schemas import (
    RegisterRequest, LoginRequest,
    UpdateProfileRequest, UserResponse,
    LoginResponse, MessageResponse,
    UserPreferenceRequest, UserPreferenceResponse,
    FcmTokenRequest,
)
from auth import (
    hash_password, verify_password,
    create_access_token, verify_token,
    save_user_session, remove_user_session
)

router = APIRouter()


# ─────────────────────────────────────────
# HELPER: Get current user from token
# ─────────────────────────────────────────

def get_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
):
    """
    Extract and verify JWT from Authorization header
    Used as dependency in protected routes

    Client sends: Authorization: Bearer <token>
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Not authenticated"
        )

    token = authorization.split(" ")[1]
    payload = verify_token(token)

    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    user = db.query(User).filter(
        User.user_id == payload["user_id"]
    ).first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="User not found or inactive"
        )

    return user


# ─────────────────────────────────────────
# ROUTE 1: Register
# POST /auth/register
# ─────────────────────────────────────────

@router.post("/auth/register",
             response_model=MessageResponse,
             status_code=201)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """
    Create new user account

    Steps:
    1. Check email not already registered
    2. Check phone not already registered
    3. Hash password (never store plain)
    4. Save to database
    5. Return success message
    """

    # Check email exists
    existing_email = db.query(User).filter(
        User.email == request.email
    ).first()
    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    # Check phone exists
    existing_phone = db.query(User).filter(
        User.phone == request.phone
    ).first()
    if existing_phone:
        raise HTTPException(
            status_code=400,
            detail="Phone number already registered"
        )

    # Create new user
    new_user = User(
        name     = request.name,
        email    = request.email,
        phone    = request.phone,
        password = hash_password(request.password),
        address  = request.address
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return MessageResponse(
        message=f"Account created successfully! Welcome {request.name}!",
        success=True
    )


# ─────────────────────────────────────────
# ROUTE 2: Login
# POST /auth/login
# ─────────────────────────────────────────

@router.post("/auth/login", response_model=LoginResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    """
    Login and get JWT token

    Steps:
    1. Find user by email
    2. Verify password
    3. Create JWT token
    4. Save session in Redis
    5. Return token + user data
    """

    # Find user
    user = db.query(User).filter(
        User.email == request.email
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Verify password
    if not verify_password(request.password, user.password):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Check active
    if not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="Account is deactivated"
        )

    # Create token with RBAC role claim
    user_role = getattr(user, "role", None) or "customer"
    token = create_access_token(
        str(user.user_id),
        user.email,
        role=user_role,
    )

    # Save session in Redis
    save_user_session(str(user.user_id), {
        "user_id": str(user.user_id),
        "name":    user.name,
        "email":   user.email,
        "phone":   user.phone,
        "role":    user_role,
    })

    return LoginResponse(
        access_token=token,
        token_type="bearer",
        user=user
    )


# ─────────────────────────────────────────
# ROUTE 3: Get Profile
# GET /users/profile
# ─────────────────────────────────────────

@router.get("/users/profile", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user)):
    """
    Get logged in user's profile
    Protected route - needs JWT token
    """
    return current_user


# ─────────────────────────────────────────
# ROUTE 4: Update Profile
# PUT /users/profile
# ─────────────────────────────────────────

@router.put("/users/profile", response_model=UserResponse)
def update_profile(
    request: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update logged in user's profile
    Protected route - needs JWT token
    """

    if request.name:
        current_user.name = request.name
    if request.phone and request.phone != current_user.phone:
        existing_phone = db.query(User).filter(
            User.phone == request.phone,
            User.user_id != current_user.user_id
        ).first()
        if existing_phone:
            raise HTTPException(
                status_code=400,
                detail="Phone number already registered"
            )
        current_user.phone = request.phone
    if request.address:
        current_user.address = request.address

    db.commit()
    db.refresh(current_user)

    return current_user


# ─────────────────────────────────────────
# ROUTE 5: Logout
# POST /auth/logout
# ─────────────────────────────────────────

@router.post("/auth/logout", response_model=MessageResponse)
def logout(current_user: User = Depends(get_current_user)):
    """
    Logout - removes session from Redis
    Protected route - needs JWT token
    """
    remove_user_session(str(current_user.user_id))

    return MessageResponse(
        message="Logged out successfully",
        success=True
    )


# ─────────────────────────────────────────
# ROUTE 6: Verify Token (for Nginx)
# GET /auth/verify
# ─────────────────────────────────────────

@router.get("/auth/verify")
def verify_token_endpoint(
    authorization: Optional[str] = Header(None)
):
    """
    Called by Nginx auth_request to verify JWT
    Returns 200 + user_id if valid
    Returns 401 if invalid
    Does NOT hit database - just validates JWT signature
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="No token")

    token = authorization.split(" ")[1]
    payload = verify_token(token)

    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")

    from fastapi.responses import Response
    r = Response(status_code=200)
    r.headers["X-User-ID"] = payload["user_id"]
    r.headers["X-User-Email"] = payload["email"]
    r.headers["X-User-Role"] = payload.get("role", "customer")
    return r


# ─────────────────────────────────────────
# ROUTE 7–9: Consented User Preferences
# GET / PUT / DELETE /users/preferences
# ─────────────────────────────────────────

@router.get("/users/preferences", response_model=UserPreferenceResponse)
def get_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(UserPreference).filter(
        UserPreference.user_id == current_user.user_id
    ).first()
    if not pref:
        return UserPreferenceResponse(user_id=str(current_user.user_id), consent_given=False)
    return pref


@router.put("/users/preferences", response_model=UserPreferenceResponse)
def upsert_preferences(
    request: UserPreferenceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(UserPreference).filter(
        UserPreference.user_id == current_user.user_id
    ).first()
    if not pref:
        pref = UserPreference(user_id=str(current_user.user_id))
        db.add(pref)
    pref.dietary_type = request.dietary_type
    pref.allergens = request.allergens
    pref.favorite_cuisines = request.favorite_cuisines
    pref.spice_level = request.spice_level
    pref.budget_inr = request.budget_inr
    pref.consent_given = request.consent_given
    db.commit()
    db.refresh(pref)
    return pref


@router.delete("/users/preferences", response_model=MessageResponse)
def delete_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(UserPreference).filter(
        UserPreference.user_id == current_user.user_id
    ).first()
    if pref:
        db.delete(pref)
        db.commit()
    return MessageResponse(message="Preferences deleted successfully.", success=True)


# ─────────────────────────────────────────
# ROUTE 10: Save Android FCM Push Token
# PUT /users/fcm-token
# ─────────────────────────────────────────

@router.put("/users/fcm-token", response_model=MessageResponse)
def save_fcm_token(
    request: FcmTokenRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.fcm_token.strip()
    if not token or len(token) > 512:
        raise HTTPException(status_code=400, detail="Invalid FCM token")
    current_user.fcm_token = token
    db.commit()
    return MessageResponse(message="Push notification token saved.", success=True)
