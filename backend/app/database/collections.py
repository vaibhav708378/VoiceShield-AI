from pymongo.database import Database
from pymongo.errors import OperationFailure


COLLECTION_NAMES = (
    "users",
    "analysis_history",
    "security_alerts",
    "speaker_profiles",
    "realtime_tickets",
)


def ensure_collections(database: Database) -> None:
    existing = set(database.list_collection_names())
    for collection_name in COLLECTION_NAMES:
        if collection_name in existing:
            continue
        try:
            database.create_collection(collection_name)
        except OperationFailure as exc:
            if exc.code != 48:
                raise