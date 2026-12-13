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
from fastapi.testclient import TestClient
from pymongo.errors import ServerSelectionTimeoutError

from app.core.config import Settings
from app.database.collections import COLLECTION_NAMES, ensure_collections
from app.database.indexes import ensure_indexes
from app.database.mongodb import initialize_mongodb
from app.main import app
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

    def test_initializer_pings_database_then_sets_collections_and_indexes(self):
        client = MagicMock()
        with (
            patch("app.database.mongodb.client", client),
            patch("app.database.mongodb.ensure_collections") as collections,
            patch("app.database.mongodb.ensure_indexes") as indexes,
        ):
            initialize_mongodb()

        client.admin.command.assert_called_once_with("ping")
        collections.assert_called_once()
        indexes.assert_called_once()

    def test_initializer_sanitizes_database_connection_errors(self):
        client = MagicMock()
        client.admin.command.side_effect = ServerSelectionTimeoutError(
            "sensitive connection detail"
        )
        with patch("app.database.mongodb.client", client):
            with self.assertRaisesRegex(
                RuntimeError, "ServerSelectionTimeoutError"
            ) as error:
                initialize_mongodb()

        self.assertNotIn("sensitive connection detail", str(error.exception))


class SettingsValidationTests(unittest.TestCase):
    def test_valid_production_settings_pass_validation(self):
        with patch.multiple(
            Settings,
            SECRET_KEY="s" * 48,
            MONGODB_URL="mongodb://localhost:27017",
            DATABASE_NAME="voiceshield_ai",
            CORS_ORIGINS=["https://app.example.com"],
            SPEAKER_MATCH_THRESHOLD=None,
        ):
            Settings.validate()

    def test_wildcard_cors_is_rejected_with_credentials_enabled(self):
        with patch.multiple(
            Settings,
            SECRET_KEY="s" * 48,
            MONGODB_URL="mongodb://localhost:27017",
            DATABASE_NAME="voiceshield_ai",
            CORS_ORIGINS=["*"],
            SPEAKER_MATCH_THRESHOLD=None,
        ):
            with self.assertRaisesRegex(RuntimeError, "CORS_ORIGINS"):
                Settings.validate()


class ApplicationLifespanTests(unittest.TestCase):
    def test_startup_validates_and_initializes_mongodb_then_closes_it(self):
        with (
            patch("app.main.settings.validate") as validate,
            patch("app.main.initialize_mongodb") as initialize,
            patch("app.main.close_mongodb") as close,
        ):
            with TestClient(app):
                pass

        validate.assert_called_once_with()
        initialize.assert_called_once_with()
        close.assert_called_once_with()


class AuthenticationRouteTests(unittest.TestCase):
    def setUp(self):
        self.secret_key_patch = patch.object(Settings, "SECRET_KEY", "s" * 48)
        self.secret_key_patch.start()
        self.addCleanup(self.secret_key_patch.stop)
        self.client = TestClient(app)

    def test_registration_returns_a_user_id(self):
        with patch(
            "app.api.routes.auth.register_user",
            return_value="user-123",
        ):
            response = self.client.post(
                "/auth/register",
                json={
                    "name": "Example User",
                    "email": "user@example.com",
                    "password": "a-long-password",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user_id"], "user-123")

    def test_duplicate_registration_returns_conflict_response(self):
        with patch("app.api.routes.auth.register_user", return_value=None):
            response = self.client.post(
                "/auth/register",
                json={
                    "name": "Example User",
                    "email": "user@example.com",
                    "password": "a-long-password",
                },
            )

        self.assertEqual(response.status_code, 400)

    def test_login_returns_a_verifiable_bearer_token(self):
        user = {"_id": ObjectId(), "password": "stored-hash"}
        with patch("app.api.routes.auth.authenticate_user", return_value=user):
            response = self.client.post(
                "/auth/login",
                json={"email": "user@example.com", "password": "a-long-password"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            verify_access_token(response.json()["access_token"]),
            str(user["_id"]),
        )

    def test_invalid_login_returns_unauthorized(self):
        with patch("app.api.routes.auth.authenticate_user", return_value=None):
            response = self.client.post(
                "/auth/login",
                json={"email": "user@example.com", "password": "incorrect"},
            )

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
