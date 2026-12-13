from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database


def ensure_indexes(database: Database) -> None:
    database.users.create_index([("email", ASCENDING)], unique=True)
    database.analysis_history.create_index(
        [("user_id", ASCENDING), ("created_at", DESCENDING)],
        name="analysis_user_created",
    )
    database.security_alerts.create_index(
        [("user_id", ASCENDING), ("created_at", DESCENDING)],
        name="alerts_user_created",
    )
    database.speaker_profiles.create_index(
        [("user_id", ASCENDING), ("created_at", DESCENDING)],
        name="speaker_profiles_user_created",
    )
    database.realtime_tickets.create_index(
        [("expires_at", ASCENDING)],
        expireAfterSeconds=0,
        name="realtime_tickets_expiry",
    )