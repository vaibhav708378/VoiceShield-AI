import secrets
import threading
import time

TICKET_TTL_SECONDS = 45
MAX_PENDING_TICKETS = 4096

_tickets: dict[str, tuple[str, float]] = {}
_tickets_lock = threading.Lock()


def create_realtime_ticket(user_id: str) -> str:
    now = time.monotonic()
    with _tickets_lock:
        expired = [
            ticket for ticket, (_, expiry) in _tickets.items() if expiry <= now
        ]
        for ticket in expired:
            del _tickets[ticket]
        if len(_tickets) >= MAX_PENDING_TICKETS:
            raise RuntimeError("Too many pending real-time connections.")

        ticket = secrets.token_urlsafe(32)
        _tickets[ticket] = (user_id, now + TICKET_TTL_SECONDS)
        return ticket


def consume_realtime_ticket(ticket: str) -> str | None:
    now = time.monotonic()
    with _tickets_lock:
        record = _tickets.pop(ticket, None)
    if record is None or record[1] <= now:
        return None
    return record[0]
