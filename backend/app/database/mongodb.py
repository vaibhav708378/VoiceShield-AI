import atexit

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.database.collections import ensure_collections
from app.database.indexes import ensure_indexes

client = MongoClient(
    settings.MONGODB_URL,
    serverSelectionTimeoutMS=3000,
    tz_aware=True,
)
db = client[settings.DATABASE_NAME]


def initialize_mongodb() -> None:
    try:
        client.admin.command("ping")
        ensure_collections(db)
        ensure_indexes(db)
    except PyMongoError as exc:
        raise RuntimeError(
            f"MongoDB initialization failed ({type(exc).__name__}); "
            "check server connectivity and database permissions."
        ) from None


def close_mongodb() -> None:
    client.close()


atexit.register(close_mongodb)