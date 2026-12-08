import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.main import app  # noqa: E402
from app.services import realtime_auth  # noqa: E402


class RealtimeTests(unittest.TestCase):
    def test_ticket_is_single_use(self):
        class TicketCollection:
            def __init__(self):
                self.records = {}

            def create_index(self, *_args, **_kwargs):
                return None

            def insert_one(self, record):
                self.records[record["_id"]] = record

            def find_one_and_delete(self, query):
                record = self.records.get(query["_id"])
                if record and record["expires_at"] > query["expires_at"]["$gt"]:
                    return self.records.pop(query["_id"])
                return None

        collection = TicketCollection()
        with patch.object(
            realtime_auth,
            "db",
            SimpleNamespace(realtime_tickets=collection),
        ):
            ticket = realtime_auth.create_realtime_ticket("user-a")

            self.assertEqual(realtime_auth.consume_realtime_ticket(ticket), "user-a")
            self.assertIsNone(realtime_auth.consume_realtime_ticket(ticket))

    def test_websocket_analyzes_consented_pcm_windows(self):
        fake_result = {
            "signals": {"deepfake": {"label": "uncertain"}},
            "risk": {"risk_level": "unknown"},
        }
        client = TestClient(app)
        with (
            patch("app.realtime.websocket.consume_realtime_ticket", return_value="user-a"),
            patch("app.realtime.websocket.analyze_stream_window", return_value=fake_result),
        ):
            with client.websocket_connect(
                "/ws/audio",
                subprotocols=["voiceshield", "one-time"],
            ) as websocket:
                websocket.send_json(
                    {
                        "type": "start",
                        "consent": True,
                        "format": "pcm_s16le",
                        "sample_rate": 16_000,
                    }
                )
                self.assertEqual(websocket.receive_json()["type"], "started")
                pcm = np.zeros(48_000, dtype="<i2").tobytes()
                for offset in range(0, len(pcm), 16_000):
                    websocket.send_bytes(pcm[offset : offset + 16_000])
                analysis = websocket.receive_json()
                self.assertEqual(analysis["type"], "analysis")
                self.assertEqual(analysis["risk"]["risk_level"], "unknown")
                websocket.send_json({"type": "finish"})
                complete = websocket.receive_json()
                self.assertEqual(complete["type"], "complete")
                self.assertEqual(complete["windows_analyzed"], 1)


if __name__ == "__main__":
    unittest.main()
