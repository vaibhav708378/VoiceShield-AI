import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "ai-engine"))

from training.evaluate_model import calculate_metrics  # noqa: E402


class ModelEvaluationTests(unittest.TestCase):
    def test_metrics_use_the_supplied_labels_and_report_error_rates(self):
        metrics = calculate_metrics(
            ["fake", "fake", "real", "real"],
            ["fake", "real", "fake", "real"],
            [0.1, 0.2, 0.3, 0.4],
        )

        self.assertEqual(metrics["sample_count"], 4)
        self.assertEqual(metrics["accuracy"], 0.5)
        self.assertEqual(metrics["precision_fake"], 0.5)
        self.assertEqual(metrics["recall_fake"], 0.5)
        self.assertEqual(metrics["false_positive_rate"], 0.5)
        self.assertEqual(metrics["false_negative_rate"], 0.5)

    def test_metrics_reject_empty_or_mismatched_results(self):
        with self.assertRaises(ValueError):
            calculate_metrics([], [], [])
        with self.assertRaises(ValueError):
            calculate_metrics(["real"], [], [0.1])


if __name__ == "__main__":
    unittest.main()
