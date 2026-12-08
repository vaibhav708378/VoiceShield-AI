import math
import json

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class BiometricEncryptionError(RuntimeError):
    """A speaker embedding could not be encrypted or recovered."""


def _fernet() -> Fernet:
    key = settings.VOICE_EMBEDDING_KEY
    if not key:
        raise BiometricEncryptionError(
            "Speaker embedding encryption is not configured."
        )
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise BiometricEncryptionError(
            "Speaker embedding encryption configuration is invalid."
        ) from exc


def validate_encryption_configuration() -> None:
    _fernet()


def encrypt_embedding(embedding: list[float]) -> str:
    try:
        encoded = json.dumps(embedding, allow_nan=False).encode("utf-8")
        return _fernet().encrypt(encoded).decode("ascii")
    except (TypeError, ValueError) as exc:
        raise BiometricEncryptionError("Speaker embedding is invalid.") from exc


def decrypt_embedding(encrypted_embedding: str) -> list[float]:
    try:
        data = _fernet().decrypt(encrypted_embedding.encode("ascii"))
        vector = json.loads(data)
        if (
            not isinstance(vector, list)
            or not vector
            or any(not isinstance(value, (int, float)) for value in vector)
            or any(not math.isfinite(value) for value in vector)
        ):
            raise ValueError("Invalid embedding format.")
        return [float(value) for value in vector]
    except (InvalidToken, UnicodeEncodeError, ValueError, TypeError) as exc:
        raise BiometricEncryptionError(
            "The stored speaker embedding could not be decrypted."
        ) from exc