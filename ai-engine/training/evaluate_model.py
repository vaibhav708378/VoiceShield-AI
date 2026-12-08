import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

INFERENCE_DIR = Path(__file__).resolve().parents[1] / "inference"
sys.path.insert(0, str(INFERENCE_DIR.parent))

from inference.audio_analysis import analyze_audio_bytes  # noqa: E402


LABELS = {
    "real": "real",
    "genuine": "real",
    "0": "real",
    "fake": "fake",
    "synthetic": "fake",
    "1": "fake",
}


def calculate_metrics(
    actual: list[str],
    predicted: list[str],
    latencies: list[float],
) -> dict[str, Any]:
    if not actual or len(actual) != len(predicted) or len(actual) != len(latencies):
        raise ValueError("Metrics require matching, non-empty result lists.")

    true_positive = sum(a == "fake" and p == "fake" for a, p in zip(actual, predicted))
    true_negative = sum(a == "real" and p == "real" for a, p in zip(actual, predicted))
    false_positive = sum(a == "real" and p == "fake" for a, p in zip(actual, predicted))
    false_negative = sum(a == "fake" and p == "real" for a, p in zip(actual, predicted))
    precision_denominator = true_positive + false_positive
    recall_denominator = true_positive + false_negative
    f1_denominator = 2 * true_positive + false_positive + false_negative
    real_denominator = true_negative + false_positive
    fake_denominator = true_positive + false_negative

    precision = (
        true_positive / precision_denominator if precision_denominator else None
    )
    recall = true_positive / recall_denominator if recall_denominator else None
    f1 = 2 * true_positive / f1_denominator if f1_denominator else None

    return {
        "sample_count": len(actual),
        "accuracy": (true_positive + true_negative) / len(actual),
        "precision_fake": precision,
        "recall_fake": recall,
        "f1_fake": f1,
        "false_positive_rate": (
            false_positive / real_denominator if real_denominator else None
        ),
        "false_negative_rate": (
            false_negative / fake_denominator if fake_denominator else None
        ),
        "confusion_matrix": {
            "true_positive_fake": true_positive,
            "true_negative_real": true_negative,
            "false_positive_fake": false_positive,
            "false_negative_fake": false_negative,
        },
        "mean_inference_seconds": sum(latencies) / len(latencies),
        "limitations": [
            "Metrics describe only the supplied labelled manifest.",
            "They do not establish performance on other speakers, languages, or devices.",
        ],
    }


def evaluate_manifest(manifest: Path) -> dict[str, Any]:
    actual: list[str] = []
    predicted: list[str] = []
    latencies: list[float] = []

    with manifest.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ValueError("The evaluation manifest contains no labelled recordings.")

    for row_number, row in enumerate(rows, start=2):
        relative_path = row.get("audio_path", "").strip()
        source_label = row.get("label", "").strip().lower()
        if not relative_path or source_label not in LABELS:
            raise ValueError(
                f"Manifest row {row_number} needs audio_path and a real/fake label."
            )
        audio_path = (manifest.parent / relative_path).resolve()
        if not audio_path.is_file():
            raise ValueError(f"Audio file in row {row_number} does not exist.")

        started = time.perf_counter()
        result = analyze_audio_bytes(audio_path.read_bytes())
        latencies.append(time.perf_counter() - started)
        if result["status"] != "available":
            raise ValueError(
                f"Model was uncertain for manifest row {row_number}; "
                "cannot compute hard-label metrics."
            )
        actual.append(LABELS[source_label])
        predicted.append(result["top_label"])

    metrics = calculate_metrics(actual, predicted, latencies)
    metrics["model_id"] = "Vansh180/deepfake-audio-wav2vec2"
    metrics["manifest"] = str(manifest)
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate the voice deepfake model against a labelled CSV manifest."
    )
    parser.add_argument(
        "manifest",
        type=Path,
        help="CSV with audio_path,label columns; paths are relative to the CSV.",
    )
    args = parser.parse_args()
    try:
        result = evaluate_manifest(args.manifest)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())