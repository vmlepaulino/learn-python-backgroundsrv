"""Tests for RabbitMQ message handlers.

Handlers are plain functions (bytes → None). No broker connection needed.
Pass a JSON-encoded payload and assert on logged output or side effects.
"""

import json
import logging
from library_worker.consumer.handlers import book_borrowed, book_returned


BORROW_PAYLOAD = {
    "borrow_id": "borrow-001",
    "book_id": "book-001",
    "member_id": "member-001",
    "due_date": "2026-05-18T00:00:00",
}

RETURN_PAYLOAD = {
    "borrow_id": "borrow-001",
    "book_id": "book-001",
    "member_id": "member-001",
}


class TestBookBorrowedHandler:
    def test_handler_runs_without_error(self):
        book_borrowed.handle(json.dumps(BORROW_PAYLOAD).encode())

    def test_handler_logs_borrow_id(self, caplog):
        with caplog.at_level(logging.INFO):
            book_borrowed.handle(json.dumps(BORROW_PAYLOAD).encode())
        assert "borrow-001" in caplog.text

    def test_handler_logs_book_and_member(self, caplog):
        with caplog.at_level(logging.INFO):
            book_borrowed.handle(json.dumps(BORROW_PAYLOAD).encode())
        assert "book-001" in caplog.text
        assert "member-001" in caplog.text


class TestBookReturnedHandler:
    def test_handler_runs_without_error(self):
        book_returned.handle(json.dumps(RETURN_PAYLOAD).encode())

    def test_handler_logs_borrow_id(self, caplog):
        with caplog.at_level(logging.INFO):
            book_returned.handle(json.dumps(RETURN_PAYLOAD).encode())
        assert "borrow-001" in caplog.text

    def test_handler_logs_book_and_member(self, caplog):
        with caplog.at_level(logging.INFO):
            book_returned.handle(json.dumps(RETURN_PAYLOAD).encode())
        assert "book-001" in caplog.text
        assert "member-001" in caplog.text
