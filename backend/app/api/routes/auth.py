import logging

from fastapi import APIRouter, Depends, HTTPException, status

from app.models.user import UserCreate, UserLogin
from app.services.auth_service import (
    register_user,
    authenticate_user,
    create_access_token,
)
from app.database.mongodb import db
from app.api.dependencies import get_current_user_id
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post("/register")
def register(user: UserCreate):
    try:
        settings.require_secret_key()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured on this server.",
        ) from exc
    try:
        user_id = register_user(
            user.name,
            user.email,
            user.password,
        )
    except Exception as exc:
        logger.exception("Could not register account")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Account registration is temporarily unavailable.",
        ) from exc

    if not user_id:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    return {
        "message": "User registered successfully",
        "user_id": user_id
    }


@router.post("/login")
def login(user: UserLogin):
    try:
        settings.require_secret_key()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured on this server.",
        ) from exc
    try:
        existing_user = authenticate_user(
            user.email,
            user.password,
        )
    except Exception as exc:
        logger.exception("Could not authenticate account")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is temporarily unavailable.",
        ) from exc

    if not existing_user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token(
        str(existing_user["_id"])
    )

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer"
    }


@router.get("/me")
def get_current_user(user_id: str = Depends(get_current_user_id)):
    from bson import ObjectId

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        )
    try:
        user = db.users.find_one({"_id": ObjectId(user_id)})
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="User profile is temporarily unavailable.",
        ) from exc

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "created_at": user["created_at"]
    }