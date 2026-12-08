import os
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]

ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE)


class Settings:
    MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
    DATABASE_NAME = os.getenv("DATABASE_NAME", "voiceshield_ai")
    SECRET_KEY = os.getenv("SECRET_KEY")
    MAX_AUDIO_UPLOAD_BYTES = int(os.getenv("MAX_AUDIO_UPLOAD_BYTES", "10485760"))
    VOICE_EMBEDDING_KEY = os.getenv("VOICE_EMBEDDING_KEY")
    SPEAKER_MATCH_THRESHOLD = os.getenv("SPEAKER_MATCH_THRESHOLD")
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    if MAX_AUDIO_UPLOAD_BYTES <= 0:
        raise RuntimeError("MAX_AUDIO_UPLOAD_BYTES must be a positive integer.")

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


settings = Settings()