from dataclasses import dataclass
from datetime import datetime


@dataclass
class BorrowingRecord:
    """Shared domain model used by both the scheduler and the consumer."""

    id: str
    book_id: str
    member_id: str
    borrowed_at: datetime
    due_date: datetime

    def is_overdue(self) -> bool:
        return datetime.now() > self.due_date
