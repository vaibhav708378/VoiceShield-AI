import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "risk-engine"))

from risk_calculator import calculate_risk  # noqa: E402


class RiskCalculatorTests(unittest.TestCase):
    def test_missing_signals_keep_overall_risk_unknown(self):
        result = calculate_risk(
            {"status": "available", "scores": {"real": 0.1, "fake": 0.9}},
            {"status": "not_requested"},
            {"status": "not_requested"},
        )

        self.assertEqual(result["risk_level"], "unknown")
        self.assertEqual(result["status"], "incomplete")
        self.assertIn("speaker", result["coverage"]["missing_or_unavailable"])
        self.assertEqual(result["partial_indicator_index"], 0.9)

    def test_complete_signals_produce_explainable_heuristic_level(self):
        result = calculate_risk(
            {"status": "available", "scores": {"real": 0.1, "fake": 0.9}},
            {"status": "available", "match": False},
            {"status": "available", "indicator_score": 60},
        )

        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["risk_level"], "high")
        self.assertEqual(
            set(result["coverage"]["available"]),
            {"deepfake", "speaker", "scam"},
        )

    def test_boolean_model_score_is_not_treated_as_numeric_evidence(self):
        result = calculate_risk(
            {"status": "available", "scores": {"fake": True}},
            {"status": "not_requested"},
            {"status": "not_requested"},
        )

        self.assertEqual(result["risk_level"], "unknown")
        self.assertIn("deepfake", result["coverage"]["missing_or_unavailable"])


if __name__ == "__main__":
    unittest.main()
