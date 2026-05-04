"""Daily cron job: log a summary of the current borrowing state.

Runs once per day at the configured hour (default 08:00 UTC).
In production this would query the database and could also email the report.
"""

import logging
from datetime import datetime
from library_worker.domain.models import BorrowingRecord

logger = logging.getLogger(__name__)


def daily_summary(borrowings: list[BorrowingRecord]) -> None:
    total = len(borrowings)
    overdue = sum(1 for b in borrowings if b.is_overdue())
    on_time = total - overdue

    logger.info("=== Daily Library Report — %s ===", datetime.now().strftime("%Y-%m-%d"))
    logger.info("  Active borrowings : %d", total)
    logger.info("  On time           : %d", on_time)
    logger.info("  Overdue           : %d", overdue)

    if overdue:
        for b in borrowings:
            if b.is_overdue():
                logger.warning(
                    "  ! overdue  borrow_id=%s  book=%s  member=%s  due=%s",
                    b.id, b.book_id, b.member_id, b.due_date.date(),
                )
