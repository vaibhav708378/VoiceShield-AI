import sys
import unittest
from pathlib import Path
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.api.dependencies import get_current_user_id  # noqa: E402
from app.api.routes.audio import _history_document  # noqa: E402
from app.main import app  # noqa: E402
from app.services.analysis_service import AudioInputError, ModelUnavailableError  # noqa: E402


class AudioApiTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_current_user_id] = lambda: "test-user"
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def post_audio(self, consent: str = "true", extra_data: dict | None = None):
        data = {"consent": consent}
        if extra_data:
            data.update(extra_data)
        return self.client.post(
            "/api/analyze",
            files={"audio": ("sample.wav", b"temporary audio", "audio/wav")},
            data=data,
        )

    def test_analysis_requires_explicit_consent(self):
        with patch("app.api.routes.audio.analyze_recording") as analyze:
            response = self.post_audio(consent="false")

        self.assertEqual(response.status_code, 400)
        analyze.assert_not_called()

    def test_analysis_returns_unknown_overall_risk_when_optional_signals_missing(self):
        result = {
            "signals": {
                "deepfake": {
                    "status": "available",
                    "label": "fake",
                    "confidence": 0.8,
                    "scores": {"real": 0.2, "fake": 0.8},
                    "audio": {"duration_seconds": 1.0, "sample_rate": 16000},
                },
                "speaker": {"status": "not_requested"},
                "scam": {"status": "not_requested"},
            },
            "risk": {"status": "incomplete", "risk_level": "unknown"},
            "retention": "audio_not_stored",
        }
        with patch("app.api.routes.audio.analyze_recording", return_value=result):
            response = self.post_audio()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["risk"]["risk_level"], "unknown")
        self.assertFalse(response.json()["history_saved"])

    def test_invalid_audio_is_a_client_error(self):
        with patch(
            "app.api.routes.audio.analyze_recording",
            side_effect=AudioInputError("unsupported audio"),
        ):
            response = self.post_audio()

        self.assertEqual(response.status_code, 422)

    def test_model_failure_returns_service_unavailable_without_a_result(self):
        with patch(
            "app.api.routes.audio.analyze_recording",
            side_effect=ModelUnavailableError("weights unavailable"),
        ):
            response = self.post_audio()

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("signals", response.json())

    def test_opted_in_history_omits_transcript_and_raw_audio(self):
        result = {
            "signals": {
                "deepfake": {
                    "status": "available",
                    "audio": {"duration_seconds": 1.0, "sample_rate": 16000},
                },
                "speaker": {"status": "not_requested"},
                "scam": {
                    "status": "available",
                    "transcript": "private spoken text",
                    "indicator_score": 30,
                },
            },
            "risk": {"status": "incomplete", "risk_level": "unknown"},
        }

        document = _history_document(result, "user-a", datetime.now(timezone.utc))

        self.assertNotIn("transcript", document["signals"]["scam"])
        self.assertNotIn("audio_data", document)
        self.assertNotIn("private spoken text", str(document))

    def test_analysis_requires_authentication(self):
        app.dependency_overrides.clear()
        response = self.client.post(
            "/api/analyze",
            files={"audio": ("sample.wav", b"temporary audio", "audio/wav")},
            data={"consent": "true"},
        )

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
