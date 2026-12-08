import io
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import soundfile as sf

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "ai-engine"))

from inference.audio_analysis import (  # noqa: E402
    AudioInputError,
    DecodedAudio,
    DeepfakeClassifier,
    ModelUnavailableError,
    decode_audio,
)


def make_wav(sample_rate: int = 44_100, duration: float = 1.0) -> bytes:
    sample_count = int(sample_rate * duration)
    tone = np.sin(
        2 * np.pi * 440 * np.arange(sample_count) / sample_rate
    ).astype(np.float32)
    stereo = np.column_stack((tone, tone))
    output = io.BytesIO()
    sf.write(output, stereo, sample_rate, format="WAV")
    return output.getvalue()


class AudioAnalysisTests(unittest.TestCase):
    def test_decode_resamples_and_downmixes_stereo(self):
        decoded = decode_audio(make_wav())
        self.assertEqual(decoded.sample_rate, 16_000)
        self.assertEqual(decoded.samples.ndim, 1)
        self.assertAlmostEqual(decoded.duration_seconds, 1.0, places=2)
        self.assertEqual(decoded.samples.size, 16_000)

    def test_decode_rejects_empty_and_too_short_audio(self):
        with self.assertRaises(AudioInputError):
            decode_audio(b"")
        with self.assertRaises(AudioInputError):
            decode_audio(make_wav(duration=0.1))
        with self.assertRaises(AudioInputError):
            decode_audio(b"not an audio file")
        with self.assertRaises(AudioInputError):
            decode_audio(make_wav(sample_rate=16_000, duration=61))
        with self.assertRaises(AudioInputError):
            decode_audio(make_wav(sample_rate=192_000))

    def test_classifier_caches_pipeline_and_returns_scores(self):
        inference_pipeline = Mock(
            return_value=[
                {"label": "real", "score": 0.2},
                {"label": "fake", "score": 0.8},
            ]
        )
        factory = Mock(return_value=inference_pipeline)
        classifier = DeepfakeClassifier(pipeline_factory=factory)
        audio = DecodedAudio(np.zeros(16_000, dtype=np.float32), 16_000, 1.0)

        first = classifier.classify(audio)
        classifier.classify(audio)

        self.assertEqual(first["label"], "fake")
        self.assertEqual(first["confidence"], 0.8)
        factory.assert_called_once()

    def test_classifier_marks_low_margin_as_uncertain(self):
        inference_pipeline = Mock(
            return_value=[
                {"label": "real", "score": 0.51},
                {"label": "fake", "score": 0.49},
            ]
        )
        classifier = DeepfakeClassifier(pipeline_factory=Mock(return_value=inference_pipeline))
        audio = DecodedAudio(np.zeros(16_000, dtype=np.float32), 16_000, 1.0)

        result = classifier.classify(audio)

        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(result["label"], "uncertain")

    def test_classifier_reports_model_failures(self):
        classifier = DeepfakeClassifier(
            pipeline_factory=Mock(side_effect=OSError("model offline"))
        )
        audio = DecodedAudio(np.zeros(16_000, dtype=np.float32), 16_000, 1.0)

        with self.assertRaises(ModelUnavailableError):
            classifier.classify(audio)

    def test_classifier_rejects_out_of_range_model_scores(self):
        classifier = DeepfakeClassifier(
            pipeline_factory=Mock(
                return_value=Mock(
                    return_value=[
                        {"label": "real", "score": -0.1},
                        {"label": "fake", "score": 1.1},
                    ]
                )
            )
        )
        audio = DecodedAudio(np.zeros(16_000, dtype=np.float32), 16_000, 1.0)

        with self.assertRaises(ModelUnavailableError):
            classifier.classify(audio)


if __name__ == "__main__":
    unittest.main()
