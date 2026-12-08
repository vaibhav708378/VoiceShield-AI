from __future__ import annotations

import os
import threading
from typing import Any, Callable

import numpy as np

from inference.audio_analysis import DecodedAudio, ModelUnavailableError

SPEAKER_MODEL_ID = os.getenv(
    "VOICE_SPEAKER_MODEL_ID",
    "speechbrain/spkrec-ecapa-voxceleb",
)


def cosine_similarity(left: list[float], right: list[float]) -> float:
    left_vector = np.asarray(left, dtype=np.float64)
    right_vector = np.asarray(right, dtype=np.float64)
    if (
        left_vector.ndim != 1
        or right_vector.ndim != 1
        or left_vector.size == 0
        or left_vector.shape != right_vector.shape
        or not np.isfinite(left_vector).all()
        or not np.isfinite(right_vector).all()
    ):
        raise ValueError("Speaker embeddings are invalid or incompatible.")

    denominator = np.linalg.norm(left_vector) * np.linalg.norm(right_vector)
    if denominator == 0:
        raise ValueError("Speaker embedding has zero magnitude.")
    return float(np.dot(left_vector, right_vector) / denominator)


def current_speaker_model_id() -> str:
    return SPEAKER_MODEL_ID


class SpeakerEmbedder:
    def __init__(
        self,
        model_id: str = SPEAKER_MODEL_ID,
        model_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.model_id = model_id
        self._model_factory = model_factory
        self._model: Any | None = None
        self._lock = threading.Lock()

    def _get_model(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        if self._model_factory is None:
                            import importlib

                            encoder_module = importlib.import_module(
                                "speechbrain.inference.speaker"
                            )
                            factory = encoder_module.EncoderClassifier.from_hparams
                            from speechbrain.utils.fetching import LocalStrategy

                            factory_options = {
                                "local_strategy": LocalStrategy.COPY,
                            }
                        else:
                            factory = self._model_factory
                            factory_options = {}
                        self._model = factory(
                            source=self.model_id,
                            savedir=os.path.join(
                                os.getenv("HF_HOME", os.path.expanduser("~/.cache/huggingface")),
                                "voiceshield-speaker-model",
                            ),
                            run_opts={"device": "cpu"},
                            **factory_options,
                        )
                    except Exception as exc:
                        raise ModelUnavailableError(
                            "The speaker embedding model could not be loaded."
                        ) from exc
        return self._model

    def embed(self, audio: DecodedAudio) -> list[float]:
        try:
            import torch

            model = self._get_model()
            waveform = torch.from_numpy(audio.samples).unsqueeze(0)
            with torch.inference_mode():
                embedding = model.encode_batch(waveform)
            vector = embedding.squeeze().detach().cpu().numpy().astype(np.float64)
        except ModelUnavailableError:
            raise
        except Exception as exc:
            raise ModelUnavailableError(
                "The speaker embedding model failed while processing audio."
            ) from exc

        if vector.ndim != 1 or vector.size == 0 or not np.isfinite(vector).all():
            raise ModelUnavailableError(
                "The speaker model returned an invalid embedding."
            )
        norm = float(np.linalg.norm(vector))
        if norm == 0:
            raise ModelUnavailableError(
                "The speaker model returned an empty embedding."
            )
        return (vector / norm).astype(np.float32).tolist()


default_speaker_embedder = SpeakerEmbedder()
