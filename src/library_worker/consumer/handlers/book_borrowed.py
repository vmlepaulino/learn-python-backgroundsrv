"""Handler for the book.borrowed routing key.

Called by the runner when a BookBorrowed event arrives on the queue.
The function receives the raw message body (bytes), parses it, and performs
any side effects (notifications, analytics updates, etc.).

Keeping handlers as plain functions — no class, no framework — makes them
trivial to unit-test: just call the function with sample bytes.
"""

import json
import logging

logger = logging.getLogger(__name__)


def handle(body: bytes) -> None:
    event = json.loads(body)
    logger.info(
        "BookBorrowed  borrow_id=%s  book=%s  member=%s  due=%s",
        event.get("borrow_id"),
        event.get("book_id"),
        event.get("member_id"),
        event.get("due_date"),
    )
    # In production:
    #   - send a "your book is due on <date>" email/push notification
    #   - increment a Prometheus counter or write to an analytics store
    #   - trigger a downstream workflow
