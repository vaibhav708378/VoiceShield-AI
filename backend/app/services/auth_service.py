from datetime import datetime, timedelta, timezone
from typing import Any

from passlib.context import CryptContext
from jose import jwt, JWTError
from pymongo.errors import DuplicateKeyError

from app.database.mongodb import db
from app.core.config import settings


pwd_context = CryptContext(
    schemes=["argon2", "bcrypt"],
    deprecated=["bcrypt"],
)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return pwd_context.verify(password, hashed_password)


def create_access_token(user_id: str) -> str:
    issued_at = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "user_id": user_id,
        "iat": issued_at,
        "exp": issued_at + timedelta(hours=24),
    }

    return jwt.encode(
        payload,
        settings.require_secret_key(),
        algorithm="HS256"
    )


def verify_access_token(token: str) -> str | None:
    try:
        payload = jwt.decode(
            token,
            settings.require_secret_key(),
            algorithms=["HS256"]
        )

        subject = payload.get("sub")
        user_id = payload.get("user_id", subject)
        if (
            not isinstance(user_id, str)
            or not user_id
            or (subject is not None and subject != user_id)
        ):
            return None

        return user_id

    except JWTError:
        return None


def register_user(name: str, email: str, password: str) -> str | None:
    email = email.strip().lower()
    existing_user = db.users.find_one({"email": email})

    if existing_user:
        return None

    user = {
        "name": name,
        "email": email,
        "password": hash_password(password),
        "created_at": datetime.now(timezone.utc)
    }

    try:
        result = db.users.insert_one(user)
    except DuplicateKeyError:
        return None

    return str(result.inserted_id)


def authenticate_user(email: str, password: str) -> dict[str, Any] | None:
    email = email.strip().lower()
    user = db.users.find_one({"email": email})

    if not user:
        return None

    if not verify_password(password, user["password"]):
        return None

    return user