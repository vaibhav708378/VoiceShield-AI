import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "ai-engine"))
sys.path.insert(0, str(ROOT_DIR / "backend"))

from inference.audio_analysis import DecodedAudio  # noqa: E402
from inference.scam_analysis import ScamAnalyzer, classify_transcript  # noqa: E402
from inference.speaker_verification import (  # noqa: E402
    SpeakerEmbedder,
    cosine_similarity,
)
from app.services.biometrics_service import (  # noqa: E402
    SpeakerModelMismatchError,
    verify_speaker_embedding,
)
from speechbrain.utils.fetching import LocalStrategy  # noqa: E402


class ScamAndSpeakerTests(unittest.TestCase):
    def test_phrase_rules_return_explainable_indicators_not_probabilities(self):
        result = classify_transcript(
            "Transfer money immediately and share your OTP. Do not tell anyone."
        )

        self.assertEqual(result["status"], "available")
        self.assertEqual(result["indicator_score"], 90)
        self.assertEqual(len(result["indicators"]), 3)
        self.assertIn("not a scam probability", result["limitations"][0])

    def test_empty_transcript_is_uncertain(self):
        result = classify_transcript("  ")

        self.assertEqual(result["status"], "uncertain")
        self.assertIsNone(result["indicator_score"])

    def test_cosine_similarity_validates_and_compares_embeddings(self):
        self.assertAlmostEqual(cosine_similarity([1.0, 0.0], [1.0, 0.0]), 1.0)
        with self.assertRaises(ValueError):
            cosine_similarity([1.0, 0.0], [1.0])

    def test_scam_analyzer_returns_transcript_and_phrase_evidence(self):
        pipeline = Mock(return_value={"text": "Send money immediately."})
        analyzer = ScamAnalyzer(pipeline_factory=Mock(return_value=pipeline))
        audio = DecodedAudio(np.zeros(16_000, dtype=np.float32), 16_000, 1.0)

        result = analyzer.analyze(audio)

        self.assertEqual(result["transcript"], "Send money immediately.")
        self.assertEqual(result["indicators"][0]["category"], "urgent_payment")
        self.assertEqual(result["indicator_score"], 30)

    def test_speaker_profile_model_mismatch_requires_reenrollment(self):
        with self.assertRaises(SpeakerModelMismatchError):
            verify_speaker_embedding(b"not read", "encrypted-profile", "old-model")

    def test_speaker_model_loading_uses_windows_compatible_copy_strategy(self):
        expected_model = object()
        with patch(
            "speechbrain.inference.speaker.EncoderClassifier.from_hparams",
            return_value=expected_model,
        ) as factory:
            actual_model = SpeakerEmbedder()._get_model()

        self.assertIs(actual_model, expected_model)
        self.assertIs(factory.call_args.kwargs["local_strategy"], LocalStrategy.COPY)


if __name__ == "__main__":
    unittest.main()
