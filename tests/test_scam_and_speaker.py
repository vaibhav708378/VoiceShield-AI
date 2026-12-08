import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "ai-engine"))

from inference.scam_analysis import classify_transcript  # noqa: E402
from inference.speaker_verification import cosine_similarity  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
