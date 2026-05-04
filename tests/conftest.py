"""Shared fixtures for background-service tests."""

import pytest
from datetime import datetime, timedelta
from library_worker.domain.models import BorrowingRecord


def make_borrowing(*, overdue: bool = False) -> BorrowingRecord:
    due = datetime.now() + timedelta(days=-1 if overdue else 14)
    return BorrowingRecord(
        id="borrow-001",
        book_id="book-001",
        member_id="member-001",
        borrowed_at=datetime.now() - timedelta(days=15 if overdue else 1),
        due_date=due,
    )


@pytest.fixture
def on_time_borrowing() -> BorrowingRecord:
    return make_borrowing(overdue=False)


@pytest.fixture
def overdue_borrowing() -> BorrowingRecord:
    return make_borrowing(overdue=True)
