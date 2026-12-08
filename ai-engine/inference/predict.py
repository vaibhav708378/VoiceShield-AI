import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from transformers import pipeline

MODEL_ID = "Vansh180/deepfake-audio-wav2vec2"
MODEL_SAMPLE_RATE = 16_000


def predict_audio(audio_path: str) -> bool:
    path = Path(audio_path)

    if not path.is_file():
        print(f"ERROR: Audio file not found: {path}", file=sys.stderr)
        return False

    try:
        audio, sample_rate = sf.read(path, dtype="float32")
        if audio.ndim == 2:
            audio = audio.mean(axis=1)
        elif audio.ndim != 1:
            raise ValueError(
                f"Expected mono or multichannel audio, got {audio.ndim} dimensions"
            )

        if sample_rate != MODEL_SAMPLE_RATE:
            divisor = math.gcd(sample_rate, MODEL_SAMPLE_RATE)
            audio = resample_poly(
                audio,
                MODEL_SAMPLE_RATE // divisor,
                sample_rate // divisor,
            ).astype(np.float32)
            sample_rate = MODEL_SAMPLE_RATE

        print(f"Loading audio: {path}")
        detector = pipeline(
            "audio-classification",
            model=MODEL_ID,
            device=-1,
        )
        results = detector(
            {"raw": audio, "sampling_rate": sample_rate},
            top_k=None,
        )

        print("\nModel output (not yet validated):")
        for result in results:
            print(
                f"Label: {result['label']}, "
                f"Score: {result['score']:.4f}"
            )

        print(
            "\nNote: scores are model outputs, not verified "
            "probabilities of fraud or voice cloning."
        )
        return True

    except Exception as exc:
        print(
            f"Model loading or inference failed: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return False


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            'Usage: python predict.py "D:\\path\\to\\audio.wav"'
        )
        raise SystemExit(1)

    if not predict_audio(sys.argv[1]):
        raise SystemExit(1)
