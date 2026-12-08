from __future__ import annotations

import io
import math
import os
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

MODEL_ID = os.getenv(
    "VOICE_DEEPFAKE_MODEL_ID",
    "Vansh180/deepfake-audio-wav2vec2",
)
MODEL_SAMPLE_RATE = 16_000
MIN_AUDIO_SECONDS = 0.25
MAX_AUDIO_SECONDS = 60
MAX_INPUT_SAMPLE_RATE = 96_000
MAX_INPUT_CHANNELS = 2
MIN_CONFIDENCE = 0.55


class AudioInputError(ValueError):
    """The supplied audio cannot be processed by the model."""


class ModelUnavailableError(RuntimeError):
    """The pretrained model could not be loaded or returned invalid output."""


@dataclass(frozen=True)
class DecodedAudio:
    samples: np.ndarray
    sample_rate: int
    duration_seconds: float


def decode_audio(data: bytes) -> DecodedAudio:
    if not data:
        raise AudioInputError("The uploaded audio is empty.")

    try:
        with sf.SoundFile(io.BytesIO(data)) as source:
            sample_rate = source.samplerate
            if sample_rate <= 0:
                raise AudioInputError("The audio sample rate is invalid.")
            if source.frames / sample_rate > MAX_AUDIO_SECONDS:
                raise AudioInputError(
                    f"Audio must be no longer than {MAX_AUDIO_SECONDS:g} seconds."
                )
            if sample_rate > MAX_INPUT_SAMPLE_RATE:
                raise AudioInputError(
                    f"Audio sample rate must not exceed {MAX_INPUT_SAMPLE_RATE} Hz."
                )
            if source.channels > MAX_INPUT_CHANNELS:
                raise AudioInputError(
                    f"Audio must contain no more than {MAX_INPUT_CHANNELS} channels."
                )
            samples = source.read(dtype="float32", always_2d=False)
    except AudioInputError:
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        raise AudioInputError("The file is not a supported audio recording.") from exc

    return prepare_audio_samples(samples, sample_rate)


def prepare_audio_samples(samples: np.ndarray, sample_rate: int) -> DecodedAudio:
    samples = np.asarray(samples, dtype=np.float32)
    if samples.ndim == 2:
        samples = samples.mean(axis=1)
    elif samples.ndim != 1:
        raise AudioInputError("Audio must contain one or more channels.")

    if not sample_rate or samples.size == 0:
        raise AudioInputError("The audio recording contains no samples.")

    duration = samples.size / sample_rate
    if duration < MIN_AUDIO_SECONDS:
        raise AudioInputError(
            f"Audio must be at least {MIN_AUDIO_SECONDS:g} seconds long."
        )
    if duration > MAX_AUDIO_SECONDS:
        raise AudioInputError(
            f"Audio must be no longer than {MAX_AUDIO_SECONDS} seconds."
        )
    if not np.isfinite(samples).all():
        raise AudioInputError("Audio contains invalid numeric samples.")

    if sample_rate != MODEL_SAMPLE_RATE:
        divisor = math.gcd(sample_rate, MODEL_SAMPLE_RATE)
        samples = resample_poly(
            samples,
            MODEL_SAMPLE_RATE // divisor,
            sample_rate // divisor,
        ).astype(np.float32, copy=False)

    return DecodedAudio(
        samples=np.asarray(samples, dtype=np.float32),
        sample_rate=MODEL_SAMPLE_RATE,
        duration_seconds=duration,
    )


class DeepfakeClassifier:
    def __init__(
        self,
        model_id: str = MODEL_ID,
        pipeline_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.model_id = model_id
        self._pipeline_factory = pipeline_factory
        self._pipeline: Any | None = None
        self._lock = threading.Lock()
        self._inference_lock = threading.Lock()

    def _get_pipeline(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline

        with self._lock:
            if self._pipeline is None:
                try:
                    if self._pipeline_factory is None:
                        from transformers import pipeline

                        factory = pipeline
                    else:
                        factory = self._pipeline_factory
                    self._pipeline = factory(
                        "audio-classification",
                        model=self.model_id,
                        device=-1,
                    )
                except Exception as exc:
                    raise ModelUnavailableError(
                        "The deepfake model could not be loaded."
                    ) from exc

        return self._pipeline

    def classify(self, audio: DecodedAudio) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            with self._inference_lock:
                raw_scores = self._get_pipeline()(
                    {
                        "raw": audio.samples,
                        "sampling_rate": audio.sample_rate,
                    },
                    top_k=None,
                )
        except ModelUnavailableError:
            raise
        except Exception as exc:
            raise ModelUnavailableError(
                "The deepfake model failed while analyzing the audio."
            ) from exc

        scores: dict[str, float] = {}
        try:
            for item in raw_scores:
                if not isinstance(item, dict):
                    raise ValueError("Invalid classifier result item.")
                label = str(item.get("label", "")).strip().lower()
                raw_score = item.get("score")
                if isinstance(raw_score, bool):
                    raise ValueError("Invalid classifier score.")
                score = float(raw_score)
                if (
                    label not in {"real", "fake"}
                    or not math.isfinite(score)
                    or not 0 <= score <= 1
                    or label in scores
                ):
                    raise ValueError("Unsupported classifier output.")
                scores[label] = score
        except (AttributeError, TypeError, ValueError, OverflowError) as exc:
            raise ModelUnavailableError(
                "The deepfake model returned an unsupported result."
            ) from exc

        if set(scores) != {"real", "fake"}:
            raise ModelUnavailableError(
                "The deepfake model did not return both expected classes."
            )

        predicted_label = max(scores, key=scores.get)
        confidence = scores[predicted_label]
        status = "available" if confidence >= MIN_CONFIDENCE else "uncertain"
        return {
            "status": status,
            "label": predicted_label if status == "available" else "uncertain",
            "top_label": predicted_label,
            "confidence": confidence,
            "scores": scores,
            "model_id": self.model_id,
            "inference_seconds": round(time.perf_counter() - started, 4),
            "limitations": [
                "Scores are model outputs and are not calibrated probabilities.",
                "This result is not proof of identity, fraud, or synthetic speech.",
            ],
        }


default_classifier = DeepfakeClassifier()


def analyze_audio_bytes(data: bytes) -> dict[str, Any]:
    decoded = decode_audio(data)
    result = default_classifier.classify(decoded)
    result["audio"] = {
        "duration_seconds": round(decoded.duration_seconds, 3),
        "sample_rate": decoded.sample_rate,
    }
    return result
