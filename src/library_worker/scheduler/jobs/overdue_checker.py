"""Hourly job: scan active borrowings and warn about overdue ones.

In production this function would query the database or call the Library API.
Here the store is an in-memory list injected by the runner so the function
itself stays pure and is easy to unit-test.
"""

import logging
from library_worker.domain.models import BorrowingRecord

logger = logging.getLogger(__name__)


def check_overdue(borrowings: list[BorrowingRecord]) -> list[BorrowingRecord]:
    """Log a warning for every overdue borrowing. Returns the overdue subset."""
    overdue = [b for b in borrowings if b.is_overdue()]

    if not overdue:
        logger.info("Overdue check complete — no overdue borrowings")
        return []

    for b in overdue:
        logger.warning(
            "OVERDUE borrow_id=%s  book=%s  member=%s  was due %s",
            b.id,
            b.book_id,
            b.member_id,
            b.due_date.isoformat(),
        )
    logger.info("Overdue check complete — %d overdue borrowing(s) found", len(overdue))
    return overdue
