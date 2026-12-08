from typing import Any

from app.services.engine_paths import AI_ENGINE_DIR

from inference.audio_analysis import (  # noqa: E402
    AudioInputError,
    ModelUnavailableError,
    analyze_audio_bytes,
    decode_audio,
    default_classifier,
    prepare_audio_samples,
)
from inference.scam_analysis import default_scam_analyzer  # noqa: E402
from risk_calculator import calculate_risk  # noqa: E402

from app.services.biometrics_service import (
    SpeakerModelMismatchError,
    verify_speaker_embedding,
)
from security.encryption.voice_embedding_crypto import BiometricEncryptionError

if not AI_ENGINE_DIR.is_dir():
    raise RuntimeError("The AI engine directory is missing.")


def analyze_recording(
    audio_data: bytes,
    include_scam_analysis: bool = False,
    encrypted_speaker_embedding: str | None = None,
    speaker_embedding_model_id: str | None = None,
) -> dict[str, Any]:
    deepfake = analyze_audio_bytes(audio_data)
    speaker = {"status": "not_requested"}
    scam = {"status": "not_requested"}

    if encrypted_speaker_embedding:
        try:
            speaker = verify_speaker_embedding(
                audio_data,
                encrypted_speaker_embedding,
                speaker_embedding_model_id,
            )
        except (
            BiometricEncryptionError,
            ModelUnavailableError,
            SpeakerModelMismatchError,
        ):
            speaker = {
                "status": "unavailable",
                "match": None,
                "explanation": "Speaker verification could not be completed.",
            }

    if include_scam_analysis:
        try:
            scam = default_scam_analyzer.analyze(decode_audio(audio_data))
        except ModelUnavailableError:
            scam = {
                "status": "unavailable",
                "indicator_score": None,
                "explanation": "Speech-to-text analysis could not be completed.",
            }

    risk = calculate_risk(deepfake, speaker, scam)

    return {
        "signals": {
            "deepfake": deepfake,
            "speaker": speaker,
            "scam": scam,
        },
        "risk": risk,
        "retention": "audio_not_stored",
    }


def analyze_stream_window(samples: Any, sample_rate: int) -> dict[str, Any]:
    decoded = prepare_audio_samples(samples, sample_rate)
    deepfake = default_classifier.classify(decoded)
    deepfake["audio"] = {
        "duration_seconds": round(decoded.duration_seconds, 3),
        "sample_rate": decoded.sample_rate,
    }
    speaker = {"status": "not_requested"}
    scam = {"status": "not_requested"}
    return {
        "signals": {
            "deepfake": deepfake,
            "speaker": speaker,
            "scam": scam,
        },
        "risk": calculate_risk(deepfake, speaker, scam),
        "retention": "audio_not_stored",
    }


__all__ = [
    "AudioInputError",
    "ModelUnavailableError",
    "analyze_recording",
    "analyze_stream_window",
]
