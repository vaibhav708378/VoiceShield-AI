import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.core.config import settings  # noqa: E402
from security.encryption.voice_embedding_crypto import (  # noqa: E402
    BiometricEncryptionError,
    decrypt_embedding,
    encrypt_embedding,
)


class EmbeddingEncryptionTests(unittest.TestCase):
    def test_embeddings_round_trip_only_with_configured_key(self):
        key = Fernet.generate_key().decode("ascii")
        with patch.object(settings, "VOICE_EMBEDDING_KEY", key):
            encrypted = encrypt_embedding([0.25, -0.5, 0.75])
            self.assertEqual(decrypt_embedding(encrypted), [0.25, -0.5, 0.75])
            self.assertNotIn("0.25", encrypted)

    def test_embedding_encryption_fails_closed_without_key(self):
        with patch.object(settings, "VOICE_EMBEDDING_KEY", None):
            with self.assertRaises(BiometricEncryptionError):
                encrypt_embedding([1.0, 0.0])


if __name__ == "__main__":
    unittest.main()
