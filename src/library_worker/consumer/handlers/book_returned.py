"""Handler for the book.returned routing key.

Called by the runner when a BookReturned event arrives on the queue.
"""

import json
import logging

logger = logging.getLogger(__name__)


def handle(body: bytes) -> None:
    event = json.loads(body)
    logger.info(
        "BookReturned  borrow_id=%s  book=%s  member=%s",
        event.get("borrow_id"),
        event.get("book_id"),
        event.get("member_id"),
    )
    # In production:
    #   - notify members on a waitlist that the book is available
    #   - remove the borrowing from an analytics store
    #   - trigger a late-fee calculation if the book was overdue
