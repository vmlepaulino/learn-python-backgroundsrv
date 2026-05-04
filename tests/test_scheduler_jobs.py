"""Tests for scheduler job functions.

Jobs are pure functions (they take a list, return a result / log output).
No scheduler or external service is needed — just call the function directly.
"""

import json
from library_worker.scheduler.jobs.overdue_checker import check_overdue
from library_worker.scheduler.jobs.daily_summary import daily_summary


class TestOverdueChecker:
    def test_no_borrowings_returns_empty(self):
        result = check_overdue([])
        assert result == []

    def test_on_time_borrowing_not_flagged(self, on_time_borrowing):
        result = check_overdue([on_time_borrowing])
        assert result == []

    def test_overdue_borrowing_is_returned(self, overdue_borrowing):
        result = check_overdue([overdue_borrowing])
        assert len(result) == 1
        assert result[0] is overdue_borrowing

    def test_mixed_borrowings_only_returns_overdue(self, on_time_borrowing, overdue_borrowing):
        result = check_overdue([on_time_borrowing, overdue_borrowing])
        assert result == [overdue_borrowing]

    def test_overdue_check_logs_warning(self, overdue_borrowing, caplog):
        import logging
        with caplog.at_level(logging.WARNING):
            check_overdue([overdue_borrowing])
        assert "OVERDUE" in caplog.text
        assert overdue_borrowing.book_id in caplog.text

    def test_no_overdue_logs_info(self, on_time_borrowing, caplog):
        import logging
        with caplog.at_level(logging.INFO):
            check_overdue([on_time_borrowing])
        assert "no overdue" in caplog.text


class TestDailySummary:
    def test_runs_with_empty_store(self, caplog):
        import logging
        with caplog.at_level(logging.INFO):
            daily_summary([])
        assert "Daily Library Report" in caplog.text

    def test_counts_are_correct(self, on_time_borrowing, overdue_borrowing, caplog):
        import logging
        with caplog.at_level(logging.INFO):
            daily_summary([on_time_borrowing, overdue_borrowing])
        assert "Active borrowings : 2" in caplog.text
        assert "On time           : 1" in caplog.text
        assert "Overdue           : 1" in caplog.text
