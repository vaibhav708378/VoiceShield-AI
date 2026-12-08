from typing import Any

from app.core.config import settings
from app.services.engine_paths import AI_ENGINE_DIR  # noqa: F401
from security.encryption.voice_embedding_crypto import (
    BiometricEncryptionError,
    decrypt_embedding,
    encrypt_embedding,
    validate_encryption_configuration,
)

from inference.audio_analysis import AudioInputError, ModelUnavailableError, decode_audio
from inference.speaker_verification import (
    cosine_similarity,
    default_speaker_embedder,
)

if not AI_ENGINE_DIR.is_dir():
    raise RuntimeError("The AI engine directory is missing.")


def create_speaker_embedding(audio_data: bytes) -> list[float]:
    decoded = decode_audio(audio_data)
    return default_speaker_embedder.embed(decoded)


def encrypt_speaker_embedding(embedding: list[float]) -> str:
    return encrypt_embedding(embedding)


def validate_embedding_encryption() -> None:
    validate_encryption_configuration()


def verify_speaker_embedding(
    audio_data: bytes,
    encrypted_reference: str,
) -> dict[str, Any]:
    decoded = decode_audio(audio_data)
    current_embedding = default_speaker_embedder.embed(decoded)
    reference_embedding = decrypt_embedding(encrypted_reference)
    similarity = cosine_similarity(current_embedding, reference_embedding)
    threshold = settings.speaker_match_threshold()

    if threshold is None:
        return {
            "status": "uncertain",
            "match": None,
            "cosine_similarity": round(similarity, 4),
            "threshold": None,
            "explanation": (
                "A comparison score is available, but no validated match threshold "
                "is configured."
            ),
        }

    return {
        "status": "available",
        "match": similarity >= threshold,
        "cosine_similarity": round(similarity, 4),
        "threshold": threshold,
        "explanation": (
            "Similarity is compared with the configured threshold; this is not "
            "proof of a person's identity."
        ),
    }


__all__ = [
    "AudioInputError",
    "BiometricEncryptionError",
    "ModelUnavailableError",
    "create_speaker_embedding",
    "encrypt_speaker_embedding",
    "validate_embedding_encryption",
    "verify_speaker_embedding",
]
