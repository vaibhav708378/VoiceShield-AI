from datetime import datetime, timedelta, timezone

from passlib.context import CryptContext
from jose import jwt, JWTError
from pymongo.errors import DuplicateKeyError

from app.database.mongodb import db
from app.core.config import settings


pwd_context = CryptContext(
    schemes=["argon2", "bcrypt"],
    deprecated=["bcrypt"],
)


def hash_password(password: str):
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str):
    return pwd_context.verify(password, hashed_password)


def create_access_token(user_id: str):
    expire = datetime.now(timezone.utc) + timedelta(hours=24)

    payload = {
        "user_id": user_id,
        "exp": expire
    }

    return jwt.encode(
        payload,
        settings.require_secret_key(),
        algorithm="HS256"
    )


def verify_access_token(token: str):
    try:
        payload = jwt.decode(
            token,
            settings.require_secret_key(),
            algorithms=["HS256"]
        )

        user_id = payload.get("user_id")

        if user_id is None:
            return None

        return user_id

    except (JWTError, RuntimeError):
        return None


def register_user(name: str, email: str, password: str):
    email = email.strip().lower()
    db.users.create_index("email", unique=True)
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


def authenticate_user(email: str, password: str):
    email = email.strip().lower()
    user = db.users.find_one({"email": email})

    if not user:
        return None

    if not verify_password(password, user["password"]):
        return None

    return user