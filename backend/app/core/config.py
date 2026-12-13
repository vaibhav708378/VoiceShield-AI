import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]

ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE)


def _positive_int_setting(name: str, default: str) -> int:
    value = os.getenv(name, default)
    try:
        parsed = int(value)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a positive integer.") from exc
    if parsed <= 0:
        raise RuntimeError(f"{name} must be a positive integer.")
    return parsed


class Settings:
    MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
    DATABASE_NAME = os.getenv("DATABASE_NAME", "voiceshield_ai")
    SECRET_KEY = os.getenv("SECRET_KEY")
    MAX_AUDIO_UPLOAD_BYTES = _positive_int_setting(
        "MAX_AUDIO_UPLOAD_BYTES", "10485760"
    )
    VOICE_EMBEDDING_KEY = os.getenv("VOICE_EMBEDDING_KEY")
    SPEAKER_MATCH_THRESHOLD = os.getenv("SPEAKER_MATCH_THRESHOLD")
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    @classmethod
    def require_secret_key(cls) -> str:
        if not cls.SECRET_KEY or len(cls.SECRET_KEY) < 32:
            raise RuntimeError(
                "Set SECRET_KEY to a randomly generated value of at least 32 characters."
            )
        return cls.SECRET_KEY

    @classmethod
    def speaker_match_threshold(cls) -> float | None:
        if not cls.SPEAKER_MATCH_THRESHOLD:
            return None
        try:
            threshold = float(cls.SPEAKER_MATCH_THRESHOLD)
        except ValueError as exc:
            raise RuntimeError(
                "SPEAKER_MATCH_THRESHOLD must be a number from 0 to 1."
            ) from exc
        if not 0 <= threshold <= 1:
            raise RuntimeError("SPEAKER_MATCH_THRESHOLD must be a number from 0 to 1.")
        return threshold

    @classmethod
    def validate(cls) -> None:
        cls.require_secret_key()

        if not cls.MONGODB_URL.startswith(("mongodb://", "mongodb+srv://")):
            raise RuntimeError(
                "MONGODB_URL must be a mongodb:// or mongodb+srv:// URI."
            )
        if not cls.DATABASE_NAME or any(
            character in cls.DATABASE_NAME for character in '/\\."$*<>:|?'
        ):
            raise RuntimeError("DATABASE_NAME is not a valid MongoDB database name.")
        if "*" in cls.CORS_ORIGINS:
            raise RuntimeError(
                "CORS_ORIGINS cannot contain '*' while credentialed requests are enabled."
            )
        cls.speaker_match_threshold()


settings = Settings()