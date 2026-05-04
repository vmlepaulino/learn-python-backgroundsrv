# Python Background Services — Library Catalog Workers

A learning project demonstrating how to build long-running background services
in Python using the same Library Catalog domain as the other repos in this series.

Two independent services are implemented:

| Service | Technology | When it runs |
|---|---|---|
| **Scheduler** | APScheduler | Continuously, fires jobs on a time trigger |
| **Consumer** | pika (RabbitMQ) | Continuously, wakes up when a message arrives |

---

## What is a Background Service?

A background service is a process that runs independently of HTTP requests.
It does work triggered by **time** or **events**, not by a user clicking something.

| Trigger | Use when |
|---|---|
| HTTP request | User or system actively asks for a result right now |
| Time (cron / interval) | Work must happen on a schedule regardless of traffic |
| Message (queue) | Work must happen in response to something that already happened |

**Examples in the Library Catalog domain:**
- Check for overdue books every hour → time-triggered
- Send a "due soon" reminder when a book is borrowed → event-triggered

---

## Project Structure

```
learn-python-backgroundsrv/
├── pyproject.toml
├── requirements.txt
├── .env.example
│
├── src/library_worker/
│   ├── config.py                          # Shared Settings (pydantic-settings)
│   │
│   ├── domain/
│   │   └── models.py                      # BorrowingRecord — shared domain entity
│   │
│   ├── scheduler/                         # Time-triggered service (APScheduler)
│   │   ├── __main__.py                    # python -m library_worker.scheduler
│   │   ├── runner.py                      # Scheduler setup + graceful shutdown
│   │   └── jobs/
│   │       ├── overdue_checker.py         # Interval job: find overdue borrowings
│   │       └── daily_summary.py           # Cron job: daily borrowing report
│   │
│   └── consumer/                          # Event-triggered service (RabbitMQ)
│       ├── __main__.py                    # python -m library_worker.consumer
│       ├── runner.py                      # Connection + consume loop + shutdown
│       ├── publisher.py                   # Demo publisher for manual testing
│       └── handlers/
│           ├── book_borrowed.py           # Handles book.borrowed events
│           └── book_returned.py           # Handles book.returned events
│
└── tests/
    ├── conftest.py
    ├── test_scheduler_jobs.py             # Pure function tests — no scheduler needed
    └── test_consumer_handlers.py          # Pure function tests — no broker needed
```

---

## Service 1 — Scheduler (APScheduler)

### What is APScheduler?

**APScheduler** (Advanced Python Scheduler) is the most widely used Python
scheduling library. It runs jobs inside your own process on configurable triggers.

| Alternative | When to use instead |
|---|---|
| `schedule` | Simpler but limited — no persistence, no timezone support |
| `Celery beat` | When you already use Celery for task queues |
| `cron` (OS) | When you want the OS to manage restarts, not Python |
| Cloud schedulers | When you run in AWS/GCP/Azure and want managed scheduling |

### Scheduler types

| Type | Behaviour |
|---|---|
| `BlockingScheduler` | Blocks the main thread — good for a process whose only job is scheduling |
| `BackgroundScheduler` | Runs in a thread — good when the main thread does other work (e.g. a FastAPI app that also runs jobs) |

This project uses `BlockingScheduler` because each service is its own process.

### Trigger types

```python
# Interval trigger — fire every N minutes
IntervalTrigger(minutes=60)

# Cron trigger — fire at a specific time of day, like a crontab expression
CronTrigger(hour=8, minute=0)      # 08:00 UTC every day
CronTrigger(day_of_week="mon-fri") # Weekdays only
CronTrigger(hour="*/6")            # Every 6 hours
```

### Job options used in this project

```python
scheduler.add_job(
    fn,
    trigger=IntervalTrigger(minutes=60),
    id="overdue_checker",          # unique ID — used for replacement and logging
    max_instances=1,               # don't start a second run if the first is slow
    misfire_grace_time=60,         # fire up to 60 s late before skipping the slot
    replace_existing=True,         # re-register safely on process restart
)
```

### Design: pure job functions

Jobs are plain functions that receive their data as arguments:

```python
# overdue_checker.py — no scheduler import, no global state
def check_overdue(borrowings: list[BorrowingRecord]) -> list[BorrowingRecord]:
    overdue = [b for b in borrowings if b.is_overdue()]
    ...
    return overdue
```

The runner wraps each job in a closure that supplies the data source:

```python
# runner.py
borrowing_store: list[BorrowingRecord] = []   # populated by a DB query in production

scheduler.add_job(
    lambda: check_overdue(borrowing_store),    # closure captures the store
    trigger=IntervalTrigger(minutes=settings.overdue_check_interval_minutes),
)
```

**Why?** Pure functions are trivial to test — no scheduler, no process, no fixtures:

```python
def test_overdue_borrowing_is_returned(overdue_borrowing):
    result = check_overdue([overdue_borrowing])
    assert len(result) == 1
```

### Graceful shutdown

`BlockingScheduler` handles `SIGINT` (Ctrl-C) automatically.
The runner adds a `SIGTERM` handler for Docker and systemd:

```python
def _on_sigterm(signum, frame):
    logger.info("SIGTERM received — shutting down scheduler")
    scheduler.shutdown(wait=False)
    sys.exit(0)

signal.signal(signal.SIGTERM, _on_sigterm)
```

---

## Service 2 — RabbitMQ Consumer (pika)

### What is RabbitMQ?

RabbitMQ is a **message broker** — a server that receives messages from
publishers and delivers them to consumers. It decouples the sender from the
receiver: the web API publishes a `book.borrowed` event and moves on; the
consumer processes it asynchronously, independently, at its own pace.

### Key concepts

```
Publisher ──► Exchange ──► Queue ──► Consumer
```

| Concept | What it is |
|---|---|
| **Exchange** | Receives messages from publishers and routes them to queues |
| **Queue** | Stores messages until a consumer takes them |
| **Routing key** | A string label on the message (`book.borrowed`) |
| **Binding** | Rule that connects an exchange to a queue via a routing key pattern |
| **Acknowledgment** | The consumer tells the broker "I processed this" — only then is it removed |

### Exchange types

| Type | Routing logic |
|---|---|
| `direct` | Exact match on routing key |
| `topic` | Pattern match — `book.*` matches `book.borrowed` and `book.returned` |
| `fanout` | Sends to every bound queue, ignores routing key |
| `headers` | Routes on message header attributes |

This project uses a **topic** exchange so that future event types (e.g.
`book.reserved`) are automatically routed without changing the topology.

### Reliability

```
           success → basic_ack   → message removed from queue ✓
handler ─┤
           failure → basic_nack  → message sent to dead-letter queue
                     requeue=False  (not re-queued — avoids infinite loop)
```

**Manual acknowledgment** means that if the consumer process crashes mid-handler,
RabbitMQ will re-deliver the message to the next available consumer. Nothing is lost.

**prefetch_count** limits how many unacknowledged messages the broker sends at
once. Without it, a slow consumer would buffer everything in memory.

```python
channel.basic_qos(prefetch_count=10)  # fair dispatch
```

### Design: pure handler functions

Handlers receive raw bytes and process them. No broker, no channel, no imports:

```python
# handlers/book_borrowed.py
def handle(body: bytes) -> None:
    event = json.loads(body)
    logger.info("BookBorrowed  borrow_id=%s ...", event["borrow_id"])
    # send notification, update analytics, etc.
```

The runner owns the connection and dispatches to handlers by routing key:

```python
ROUTING = {
    "book.borrowed": book_borrowed.handle,
    "book.returned": book_returned.handle,
}

def on_message(ch, method, properties, body):
    handler = ROUTING.get(method.routing_key)
    try:
        handler(body)
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception:
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
```

Adding a new event type means adding one handler file and one line to `ROUTING`.

---

## Quick Start

### Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### Run the scheduler

The scheduler starts immediately and fires jobs on their configured triggers.
Jobs also fire once at startup so you see output right away during development.

```powershell
$env:PYTHONPATH = "src"
python -m library_worker.scheduler
```

```
2026-05-04T19:00:00  INFO  library_worker.scheduler.runner  Scheduler starting — 2 job(s) registered
2026-05-04T19:00:00  INFO  library_worker.scheduler.jobs.overdue_checker  Overdue check complete — no overdue borrowings
2026-05-04T19:00:00  INFO  library_worker.scheduler.jobs.daily_summary  === Daily Library Report — 2026-05-04 ===
```

### Run the consumer (requires RabbitMQ)

Start RabbitMQ locally with Docker:

```powershell
docker run --rm -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```

The management UI is available at `http://localhost:15672` (guest / guest).

Start the consumer:

```powershell
$env:PYTHONPATH = "src"
python -m library_worker.consumer
```

In a second terminal, publish sample events:

```powershell
$env:PYTHONPATH = "src"
python -m library_worker.consumer.publisher
```

You will see the consumer log the received events:

```
2026-05-04T19:01:00  INFO  ...book_borrowed  BookBorrowed  borrow_id=... book=... member=...
2026-05-04T19:01:00  INFO  ...book_returned  BookReturned  borrow_id=... book=... member=...
```

### Run tests (no RabbitMQ, no scheduler needed)

```powershell
python -m pytest
```

---

## Configuration

All settings are read from environment variables or `.env`.
Copy `.env.example` to `.env` to customise.

| Key | Default | Used by |
|---|---|---|
| `OVERDUE_CHECK_INTERVAL_MINUTES` | `60` | Scheduler |
| `DAILY_REPORT_CRON_HOUR` | `8` | Scheduler |
| `DAILY_REPORT_CRON_MINUTE` | `0` | Scheduler |
| `RABBITMQ_URL` | `amqp://guest:guest@localhost:5672/` | Consumer |
| `RABBITMQ_EXCHANGE` | `library.events` | Consumer |
| `RABBITMQ_QUEUE` | `library.worker` | Consumer |
| `RABBITMQ_PREFETCH_COUNT` | `10` | Consumer |

---

## Running as a System Service

In production each service runs as a managed process — systemd on Linux,
a Docker container, or a cloud-managed worker.

**systemd unit (Linux):**

```ini
[Unit]
Description=Library Scheduler
After=network.target

[Service]
ExecStart=/usr/bin/python -m library_worker.scheduler
WorkingDirectory=/opt/library-worker
EnvironmentFile=/opt/library-worker/.env
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

**Dockerfile:**

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY src/ src/
ENV PYTHONPATH=src
CMD ["python", "-m", "library_worker.consumer"]
```

Run two containers from the same image with different `CMD` to get both services.
