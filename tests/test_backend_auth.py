import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from bson import ObjectId
from jose import jwt

from app.core.config import Settings
from app.database.collections import COLLECTION_NAMES, ensure_collections
from app.database.indexes import ensure_indexes
from app.services.auth_service import (
    create_access_token,
    register_user,
    verify_access_token,
)


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.secret_key_patch = patch.object(Settings, "SECRET_KEY", "s" * 48)
        self.secret_key_patch.start()
        self.addCleanup(self.secret_key_patch.stop)

    def test_new_access_tokens_use_a_subject_and_remain_verifiable(self):
        token = create_access_token("user-123")

        payload = jwt.decode(token, "s" * 48, algorithms=["HS256"])
        self.assertEqual(payload["sub"], "user-123")
        self.assertEqual(payload["user_id"], "user-123")
        self.assertEqual(verify_access_token(token), "user-123")

    def test_legacy_user_id_tokens_remain_verifiable(self):
        token = jwt.encode(
            {
                "user_id": "legacy-user",
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            },
            "s" * 48,
            algorithm="HS256",
        )

        self.assertEqual(verify_access_token(token), "legacy-user")

    def test_expired_and_malformed_tokens_are_rejected(self):
        expired_token = jwt.encode(
            {
                "user_id": "user-123",
                "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            },
            "s" * 48,
            algorithm="HS256",
        )

        self.assertIsNone(verify_access_token(expired_token))
        self.assertIsNone(verify_access_token("not-a-jwt"))

    def test_invalid_server_secret_is_not_silently_treated_as_bad_token(self):
        with patch.object(Settings, "SECRET_KEY", ""):
            with self.assertRaisesRegex(RuntimeError, "SECRET_KEY"):
                verify_access_token("not-a-jwt")

    def test_registration_normalizes_email_and_stores_a_hash(self):
        inserted_id = ObjectId()
        users = MagicMock()
        users.find_one.return_value = None
        users.insert_one.return_value = SimpleNamespace(inserted_id=inserted_id)

        with (
            patch("app.services.auth_service.db", SimpleNamespace(users=users)),
            patch(
                "app.services.auth_service.hash_password",
                return_value="argon2$stored-hash",
            ),
        ):
            result = register_user("Example", " User@Example.com ", "a-long-password")

        self.assertEqual(result, str(inserted_id))
        users.find_one.assert_called_once_with({"email": "user@example.com"})
        inserted_user = users.insert_one.call_args.args[0]
        self.assertEqual(inserted_user["password"], "argon2$stored-hash")
        self.assertNotEqual(inserted_user["password"], "a-long-password")


class MongoInitializationTests(unittest.TestCase):
    def test_ensure_collections_creates_missing_application_collections(self):
        database = MagicMock()
        database.list_collection_names.return_value = []

        ensure_collections(database)

        created = {call.args[0] for call in database.create_collection.call_args_list}
        self.assertEqual(created, set(COLLECTION_NAMES))

    def test_ensure_indexes_sets_unique_user_and_expiry_indexes(self):
        database = MagicMock()

        ensure_indexes(database)

        database.users.create_index.assert_called_once_with(
            [("email", 1)], unique=True
        )
        database.realtime_tickets.create_index.assert_called_once_with(
            [("expires_at", 1)],
            expireAfterSeconds=0,
            name="realtime_tickets_expiry",
        )


if __name__ == "__main__":
    unittest.main()
