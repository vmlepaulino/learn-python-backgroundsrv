"""Demo publisher — sends sample events to RabbitMQ for manual testing.

Run while the consumer is running:
    $env:PYTHONPATH = "src"
    python -m library_worker.consumer.publisher

This simulates what the Library API would publish when a book is borrowed
or returned, so you can test the consumer without running the full web service.
"""

import json
import logging
import uuid
from datetime import datetime, timedelta

import pika

from library_worker.config import Settings

logger = logging.getLogger(__name__)


def publish(settings: Settings, routing_key: str, payload: dict) -> None:
    """Publish a single JSON message to the library exchange."""
    params = pika.URLParameters(settings.rabbitmq_url)
    connection = pika.BlockingConnection(params)
    channel = connection.channel()

    channel.exchange_declare(
        exchange=settings.rabbitmq_exchange,
        exchange_type="topic",
        durable=True,
    )
    channel.basic_publish(
        exchange=settings.rabbitmq_exchange,
        routing_key=routing_key,
        body=json.dumps(payload, default=str),
        properties=pika.BasicProperties(
            content_type="application/json",
            delivery_mode=2,  # persistent — survives broker restart
        ),
    )
    connection.close()
    logger.info("Published '%s': %s", routing_key, payload)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cfg = Settings()

    borrow_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())
    member_id = str(uuid.uuid4())
    due = datetime.now() + timedelta(days=14)

    publish(cfg, "book.borrowed", {
        "borrow_id": borrow_id,
        "book_id": book_id,
        "member_id": member_id,
        "due_date": due.isoformat(),
    })

    publish(cfg, "book.returned", {
        "borrow_id": borrow_id,
        "book_id": book_id,
        "member_id": member_id,
    })
