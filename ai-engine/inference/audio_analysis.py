from __future__ import annotations

import io
import math
import os
import shutil
import subprocess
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
MAX_AUDIO_BYTES = 50 * 1024 * 1024
MAX_INPUT_SAMPLE_RATE = 96_000
MAX_INPUT_CHANNELS = 2
MIN_CONFIDENCE = 0.55
SILENCE_RMS_THRESHOLD = 1e-5
FFMPEG_DECODE_TIMEOUT_SECONDS = 30


def _read_seconds_setting(name: str, default: str, allow_zero: bool = False) -> float:
    value = os.getenv(name, default)
    try:
        seconds = float(value)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a valid number of seconds.") from exc
    if not math.isfinite(seconds) or seconds < 0 or (seconds == 0 and not allow_zero):
        requirement = "non-negative" if allow_zero else "positive"
        raise RuntimeError(f"{name} must be a finite {requirement} number of seconds.")
    return seconds


AUDIO_CHUNK_SECONDS = _read_seconds_setting("VOICE_AUDIO_CHUNK_SECONDS", "10")
AUDIO_CHUNK_OVERLAP_SECONDS = _read_seconds_setting(
    "VOICE_AUDIO_CHUNK_OVERLAP_SECONDS", "2", allow_zero=True
)
if not 1 <= AUDIO_CHUNK_SECONDS <= MAX_AUDIO_SECONDS:
    raise RuntimeError(
        "VOICE_AUDIO_CHUNK_SECONDS must be between 1 and MAX_AUDIO_SECONDS."
    )
if AUDIO_CHUNK_SECONDS - AUDIO_CHUNK_OVERLAP_SECONDS < 1:
    raise RuntimeError(
        "VOICE_AUDIO_CHUNK_OVERLAP_SECONDS must leave a chunk step of at least 1 second."
    )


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
    if len(data) > MAX_AUDIO_BYTES:
        raise AudioInputError(
            f"Audio files must not exceed {MAX_AUDIO_BYTES // (1024 * 1024)} MiB."
        )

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
    except (EOFError, OSError, RuntimeError, ValueError) as exc:
        ffmpeg_path = shutil.which("ffmpeg")
        if ffmpeg_path:
            return _decode_with_ffmpeg(data, ffmpeg_path)
        if len(data) >= 8 and data[4:8] == b"ftyp":
            raise AudioInputError(
                "M4A/MP4 audio requires FFmpeg. Install FFmpeg and add it to PATH."
            ) from exc
        raise AudioInputError(
            "The audio is corrupted or its format is unsupported."
        ) from exc

    return prepare_audio_samples(samples, sample_rate)


def prepare_audio_samples(samples: np.ndarray, sample_rate: int) -> DecodedAudio:
    try:
        samples = np.asarray(samples, dtype=np.float32)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AudioInputError("Audio samples must be numeric.") from exc

    if samples.ndim == 2:
        if not 1 <= samples.shape[1] <= MAX_INPUT_CHANNELS:
            raise AudioInputError(
                f"Audio must contain no more than {MAX_INPUT_CHANNELS} channels."
            )
        samples = samples.mean(axis=1)
    elif samples.ndim != 1:
        raise AudioInputError("Audio must contain one or more channels.")

    if (
        isinstance(sample_rate, bool)
        or not isinstance(sample_rate, (int, np.integer))
        or sample_rate <= 0
    ):
        raise AudioInputError("The audio sample rate is invalid.")
    if sample_rate > MAX_INPUT_SAMPLE_RATE:
        raise AudioInputError(
            f"Audio sample rate must not exceed {MAX_INPUT_SAMPLE_RATE} Hz."
        )
    sample_rate = int(sample_rate)

    if samples.size == 0:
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


def _decode_with_ffmpeg(data: bytes, ffmpeg_path: str) -> DecodedAudio:
    command = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        "pipe:0",
        "-t",
        str(MAX_AUDIO_SECONDS + 1),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(MODEL_SAMPLE_RATE),
        "-acodec",
        "pcm_f32le",
        "-f",
        "f32le",
        "pipe:1",
    ]
    try:
        completed = subprocess.run(
            command,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=FFMPEG_DECODE_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AudioInputError("Audio decoding exceeded the time limit.") from exc
    except OSError as exc:
        raise AudioInputError("The FFmpeg audio decoder could not be started.") from exc

    if completed.returncode != 0:
        raise AudioInputError("FFmpeg could not decode the audio recording.")
    if not completed.stdout or len(completed.stdout) % 4:
        raise AudioInputError("FFmpeg returned an incomplete audio stream.")

    samples = np.frombuffer(completed.stdout, dtype="<f4")
    return prepare_audio_samples(samples, MODEL_SAMPLE_RATE)


def _chunk_bounds(sample_count: int, sample_rate: int) -> list[tuple[int, int]]:
    chunk_samples = max(1, round(AUDIO_CHUNK_SECONDS * sample_rate))
    overlap_samples = round(AUDIO_CHUNK_OVERLAP_SECONDS * sample_rate)
    step_samples = chunk_samples - overlap_samples
    return [
        (start, min(start + chunk_samples, sample_count))
        for start in range(0, sample_count, step_samples)
    ]


def _chunk_weights(
    bounds: list[tuple[int, int]],
    sample_count: int,
    sample_rate: int,
) -> list[float]:
    centers = [(start + end) / 2 for start, end in bounds]
    edges = [0.0]
    edges.extend(
        (centers[index] + centers[index + 1]) / 2
        for index in range(len(centers) - 1)
    )
    edges.append(float(sample_count))
    return [
        max(0.0, edges[index + 1] - edges[index]) / sample_rate
        for index in range(len(bounds))
    ]


def _extract_class_scores(raw_scores: Any) -> dict[str, float]:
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
    return scores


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
        if audio.samples.size == 0:
            raise AudioInputError("The audio recording contains no samples.")
        if audio.sample_rate != MODEL_SAMPLE_RATE:
            raise AudioInputError(
                f"Audio must be prepared at {MODEL_SAMPLE_RATE} Hz before classification."
            )
        bounds = _chunk_bounds(audio.samples.size, audio.sample_rate)
        weights = _chunk_weights(bounds, audio.samples.size, audio.sample_rate)
        silent_chunks = [
            float(np.sqrt(np.mean(np.square(audio.samples[start:end], dtype=np.float64))))
            <= SILENCE_RMS_THRESHOLD
            for start, end in bounds
        ]
        if all(silent_chunks):
            raise AudioInputError("The recording contains only silence.")

        chunk_predictions: list[dict[str, Any]] = []
        weighted_scores = {"real": 0.0, "fake": 0.0}
        total_active_weight = 0.0
        try:
            with self._inference_lock:
                inference_pipeline = self._get_pipeline()
                for (start, end), weight, is_silent in zip(
                    bounds, weights, silent_chunks
                ):
                    start_seconds = start / audio.sample_rate
                    end_seconds = end / audio.sample_rate
                    if is_silent:
                        chunk_predictions.append(
                            {
                                "status": "silence",
                                "label": "uncertain",
                                "top_label": None,
                                "confidence": None,
                                "scores": None,
                                "start_seconds": round(start_seconds, 3),
                                "end_seconds": round(end_seconds, 3),
                            }
                        )
                        continue

                    raw_scores = inference_pipeline(
                        {
                            "raw": np.ascontiguousarray(audio.samples[start:end]),
                            "sampling_rate": audio.sample_rate,
                        },
                        top_k=None,
                    )
                    scores = _extract_class_scores(raw_scores)
                    top_label = max(scores, key=scores.get)
                    confidence = scores[top_label]
                    chunk_status = (
                        "available" if confidence >= MIN_CONFIDENCE else "uncertain"
                    )
                    chunk_predictions.append(
                        {
                            "status": chunk_status,
                            "label": (
                                top_label if chunk_status == "available" else "uncertain"
                            ),
                            "top_label": top_label,
                            "confidence": confidence,
                            "scores": scores,
                            "start_seconds": round(start_seconds, 3),
                            "end_seconds": round(end_seconds, 3),
                        }
                    )
                    for label in weighted_scores:
                        weighted_scores[label] += scores[label] * weight
                    total_active_weight += weight
        except ModelUnavailableError:
            raise
        except Exception as exc:
            raise ModelUnavailableError(
                "The deepfake model failed while analyzing the audio."
            ) from exc

        scores = {
            label: score / total_active_weight
            for label, score in weighted_scores.items()
        }
        predicted_label = max(scores, key=scores.get)
        confidence = scores[predicted_label]
        status = "available" if confidence >= MIN_CONFIDENCE else "uncertain"
        processing_time = round(time.perf_counter() - started, 4)
        return {
            "status": status,
            "label": predicted_label if status == "available" else "uncertain",
            "top_label": predicted_label,
            "confidence": confidence,
            "scores": scores,
            "real_probability": scores["real"],
            "fake_probability": scores["fake"],
            "chunk_predictions": chunk_predictions,
            "duration_seconds": round(audio.duration_seconds, 3),
            "model_status": "available",
            "aggregation_method": "duration_weighted_mean",
            "model_id": self.model_id,
            "processing_time_seconds": processing_time,
            "inference_seconds": processing_time,
            "limitations": [
                "Scores are model outputs and are not calibrated probabilities.",
                "This result is not proof of identity, fraud, or synthetic speech.",
                "Recording scores are a duration-weighted mean of chunk scores.",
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
