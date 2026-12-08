from __future__ import annotations

import os
import re
import threading
from typing import Any, Callable

from inference.audio_analysis import DecodedAudio, ModelUnavailableError

ASR_MODEL_ID = os.getenv("VOICE_ASR_MODEL_ID", "openai/whisper-tiny.en")

INDICATOR_GROUPS = {
    "urgent_payment": (
        "transfer money",
        "send money",
        "wire money",
        "pay immediately",
        "urgent payment",
    ),
    "credentials_or_codes": (
        "one time password",
        "verification code",
        "share your otp",
        "tell me your otp",
        "share your password",
        "share your pin",
    ),
    "threat_or_consequence": (
        "account will be blocked",
        "account will be suspended",
        "legal action",
        "you will be arrested",
        "your account is compromised",
    ),
    "secrecy_or_isolation": (
        "do not tell anyone",
        "don't tell anyone",
        "keep this secret",
        "stay on the phone",
    ),
}


def classify_transcript(text: str) -> dict[str, Any]:
    normalized = re.sub(r"\s+", " ", text.lower()).strip()
    indicators = []
    for category, phrases in INDICATOR_GROUPS.items():
        matches = [phrase for phrase in phrases if phrase in normalized]
        if matches:
            indicators.append({"category": category, "phrases": matches})

    indicator_score = min(100, 30 * len(indicators))
    return {
        "status": "available" if normalized else "uncertain",
        "classification": (
            "indicators_detected"
            if indicators
            else "no_known_indicators_detected"
            if normalized
            else "transcript_empty"
        ),
        "indicator_score": indicator_score if normalized else None,
        "indicators": indicators,
        "method": "speech_to_text_plus_transparent_phrase_rules",
        "limitations": [
            "This is a heuristic indicator score, not a scam probability.",
            "No known phrase detected does not mean the conversation is safe.",
        ],
    }


class ScamAnalyzer:
    def __init__(
        self,
        model_id: str = ASR_MODEL_ID,
        pipeline_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.model_id = model_id
        self._pipeline_factory = pipeline_factory
        self._pipeline: Any | None = None
        self._lock = threading.Lock()

    def _get_pipeline(self) -> Any:
        if self._pipeline is None:
            with self._lock:
                if self._pipeline is None:
                    try:
                        if self._pipeline_factory is None:
                            from transformers import pipeline

                            factory = pipeline
                        else:
                            factory = self._pipeline_factory
                        self._pipeline = factory(
                            "automatic-speech-recognition",
                            model=self.model_id,
                            device=-1,
                        )
                    except Exception as exc:
                        raise ModelUnavailableError(
                            "The speech-to-text model could not be loaded."
                        ) from exc
        return self._pipeline

    def analyze(self, audio: DecodedAudio) -> dict[str, Any]:
        try:
            transcription = self._get_pipeline()(
                {"raw": audio.samples, "sampling_rate": audio.sample_rate}
            )
        except ModelUnavailableError:
            raise
        except Exception as exc:
            raise ModelUnavailableError(
                "Speech-to-text failed while analyzing the audio."
            ) from exc

        if not isinstance(transcription, dict) or "text" not in transcription:
            raise ModelUnavailableError(
                "The speech-to-text model returned an unsupported result."
            )
        text = str(transcription["text"]).strip()
        return {
            **classify_transcript(text),
            "transcript": text,
            "model_id": self.model_id,
        }


default_scam_analyzer = ScamAnalyzer()
