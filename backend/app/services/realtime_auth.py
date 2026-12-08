import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from app.database.mongodb import db

TICKET_TTL_SECONDS = 45


def _ticket_id(ticket: str) -> str:
    return hashlib.sha256(ticket.encode("utf-8")).hexdigest()


def create_realtime_ticket(user_id: str) -> str:
    ticket = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=TICKET_TTL_SECONDS)
    db.realtime_tickets.create_index("expires_at", expireAfterSeconds=0)
    db.realtime_tickets.insert_one(
        {
            "_id": _ticket_id(ticket),
            "user_id": user_id,
            "expires_at": expires_at,
        }
    )
    return ticket


def consume_realtime_ticket(ticket: str) -> str | None:
    if not ticket or len(ticket) > 128:
        return None
    record = db.realtime_tickets.find_one_and_delete(
        {
            "_id": _ticket_id(ticket),
            "expires_at": {"$gt": datetime.now(timezone.utc)},
        }
    )
    if record is None:
        return None
    return str(record["user_id"])
