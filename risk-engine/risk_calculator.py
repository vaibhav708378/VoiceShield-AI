from __future__ import annotations

from typing import Any

WEIGHTS = {
    "deepfake": 0.5,
    "speaker": 0.25,
    "scam": 0.25,
}


def calculate_risk(
    deepfake: dict[str, Any],
    speaker: dict[str, Any],
    scam: dict[str, Any],
) -> dict[str, Any]:
    contributions: dict[str, dict[str, Any]] = {}
    missing: list[str] = []

    if deepfake.get("status") == "available":
        fake_score = deepfake.get("scores", {}).get("fake")
        if (
            isinstance(fake_score, (int, float))
            and not isinstance(fake_score, bool)
            and 0 <= fake_score <= 1
        ):
            contributions["deepfake"] = {
                "weight": WEIGHTS["deepfake"],
                "indicator": float(fake_score),
                "explanation": "Raw fake-class model score; not calibrated.",
            }
        else:
            missing.append("deepfake")
    else:
        missing.append("deepfake")

    if speaker.get("status") == "available" and isinstance(
        speaker.get("match"), bool
    ):
        contributions["speaker"] = {
            "weight": WEIGHTS["speaker"],
            "indicator": 0.2 if speaker["match"] else 1.0,
            "explanation": (
                "Speaker embedding comparison using the configured threshold; "
                "not proof of identity."
            ),
        }
    else:
        missing.append("speaker")

    if scam.get("status") == "available":
        indicator_score = scam.get("indicator_score")
        if (
            isinstance(indicator_score, (int, float))
            and not isinstance(indicator_score, bool)
            and 0 <= indicator_score <= 100
        ):
            contributions["scam"] = {
                "weight": WEIGHTS["scam"],
                "indicator": float(indicator_score) / 100,
                "explanation": (
                    "Rule-based transcript indicators; not a calibrated probability."
                ),
            }
        else:
            missing.append("scam")
    else:
        missing.append("scam")

    weight_total = sum(item["weight"] for item in contributions.values())
    partial_index = (
        sum(item["weight"] * item["indicator"] for item in contributions.values())
        / weight_total
        if weight_total
        else None
    )
    complete = not missing

    if complete and partial_index is not None:
        level = (
            "high"
            if partial_index >= 0.7
            else "medium"
            if partial_index >= 0.35
            else "low"
        )
        status = "complete"
    else:
        level = "unknown"
        status = "incomplete"

    return {
        "status": status,
        "risk_level": level,
        "partial_indicator_index": (
            round(partial_index, 4) if partial_index is not None else None
        ),
        "coverage": {
            "available": list(contributions),
            "missing_or_unavailable": missing,
            "weight": round(weight_total, 2),
        },
        "contributions": contributions,
        "explanation": (
            "Risk levels are heuristic decision support, not probabilities or "
            "proof. A low result does not establish that audio is safe."
        ),
    }