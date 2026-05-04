"""RabbitMQ consumer setup and consume loop.

Architecture
------------
Exchange : library.events  (topic, durable)
Queue    : library.worker  (durable)
Bindings : book.borrowed, book.returned

Message flow
------------
Publisher (web API or script) → exchange → queue → this consumer → handler

Reliability
-----------
- manual ack: the message is only removed from the queue after the handler
  succeeds. If the process crashes mid-handler, RabbitMQ re-queues the message.
- basic_nack with requeue=False on handler failure: the message is sent to the
  dead-letter queue (if configured on the broker) rather than re-queued
  forever, which would cause an infinite retry loop.
- prefetch_count: limits how many unacknowledged messages the broker sends at
  once, preventing memory exhaustion under load.
"""

import logging
import signal
import sys

import pika
import pika.exceptions

from library_worker.config import Settings
from library_worker.consumer.handlers import book_borrowed, book_returned

logger = logging.getLogger(__name__)

# Maps RabbitMQ routing keys to handler functions.
# Add new event types here without touching any other file.
ROUTING: dict[str, callable] = {
    "book.borrowed": book_borrowed.handle,
    "book.returned": book_returned.handle,
}


def run(settings: Settings) -> None:
    """Connect to RabbitMQ and start consuming. Runs until SIGINT or SIGTERM."""
    params = pika.URLParameters(settings.rabbitmq_url)
    connection = pika.BlockingConnection(params)
    channel = connection.channel()

    # --- Topology declaration ---------------------------------------------------
    # Declaring is idempotent: safe to call on every startup.
    # durable=True means the exchange/queue survive a broker restart.
    channel.exchange_declare(
        exchange=settings.rabbitmq_exchange,
        exchange_type="topic",
        durable=True,
    )
    channel.queue_declare(queue=settings.rabbitmq_queue, durable=True)

    for routing_key in ROUTING:
        channel.queue_bind(
            queue=settings.rabbitmq_queue,
            exchange=settings.rabbitmq_exchange,
            routing_key=routing_key,
        )

    # Fair dispatch: only take one message at a time until it is acknowledged.
    channel.basic_qos(prefetch_count=settings.rabbitmq_prefetch_count)

    # --- Message callback -------------------------------------------------------
    def on_message(ch, method, properties, body: bytes) -> None:
        routing_key: str = method.routing_key
        handler = ROUTING.get(routing_key)

        if handler is None:
            logger.warning("No handler registered for routing key '%s' — acking and skipping", routing_key)
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        try:
            handler(body)
            # Acknowledge only after successful processing.
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except Exception as exc:
            logger.error(
                "Handler for '%s' raised %s: %s — sending to dead-letter",
                routing_key,
                type(exc).__name__,
                exc,
            )
            # requeue=False: don't loop forever on a poison message.
            # Configure a dead-letter exchange on the queue in the broker to
            # capture these for manual inspection.
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    channel.basic_consume(
        queue=settings.rabbitmq_queue,
        on_message_callback=on_message,
    )

    # Graceful shutdown on SIGTERM.
    def _on_sigterm(signum, frame):
        logger.info("SIGTERM received — stopping consumer")
        channel.stop_consuming()
        connection.close()
        sys.exit(0)

    signal.signal(signal.SIGTERM, _on_sigterm)

    logger.info(
        "Consumer listening — exchange='%s'  queue='%s'  keys=%s",
        settings.rabbitmq_exchange,
        settings.rabbitmq_queue,
        list(ROUTING.keys()),
    )
    try:
        channel.start_consuming()
    except KeyboardInterrupt:
        logger.info("Consumer stopped")
        channel.stop_consuming()
    finally:
        if connection.is_open:
            connection.close()
