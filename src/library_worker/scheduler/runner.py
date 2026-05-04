"""APScheduler setup and entry point for the scheduler service.

Two jobs are registered:
  - overdue_checker : runs every N minutes (configurable)
  - daily_summary   : runs once per day at a configured hour (cron)

The borrowing_store list is shared between the runner and the jobs via closure.
In production, replace it with a repository that queries the database.
"""

import logging
import signal
import sys

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from library_worker.config import Settings
from library_worker.domain.models import BorrowingRecord
from library_worker.scheduler.jobs.daily_summary import daily_summary
from library_worker.scheduler.jobs.overdue_checker import check_overdue

logger = logging.getLogger(__name__)


def run(settings: Settings, borrowing_store: list[BorrowingRecord] | None = None) -> None:
    """Start the blocking scheduler. Runs until SIGINT or SIGTERM.

    Args:
        settings: application configuration.
        borrowing_store: shared mutable list that jobs read from.
            Pass your own list to pre-populate it (useful in tests).
            If omitted, an empty list is used (jobs still run but find nothing).
    """
    if borrowing_store is None:
        borrowing_store = []

    scheduler = BlockingScheduler(timezone="UTC")

    # --- Job 1: interval trigger -----------------------------------------------
    # Runs every `overdue_check_interval_minutes` minutes.
    # max_instances=1 prevents a second run starting if the first is still going.
    # misfire_grace_time=60 allows the job to fire up to 60 seconds late before
    # it is considered missed (relevant when the process was paused or sleeping).
    scheduler.add_job(
        lambda: check_overdue(borrowing_store),
        trigger=IntervalTrigger(minutes=settings.overdue_check_interval_minutes),
        id="overdue_checker",
        name="Overdue book checker",
        max_instances=1,
        misfire_grace_time=60,
        replace_existing=True,
    )

    # --- Job 2: cron trigger ----------------------------------------------------
    # Runs once per day at the configured hour and minute (UTC).
    scheduler.add_job(
        lambda: daily_summary(borrowing_store),
        trigger=CronTrigger(
            hour=settings.daily_report_cron_hour,
            minute=settings.daily_report_cron_minute,
        ),
        id="daily_summary",
        name="Daily borrowing summary",
        max_instances=1,
        replace_existing=True,
    )

    # Graceful shutdown on SIGTERM (sent by systemd / Docker stop).
    # KeyboardInterrupt (SIGINT / Ctrl-C) is handled by BlockingScheduler itself.
    def _on_sigterm(signum, frame):
        logger.info("SIGTERM received — shutting down scheduler")
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGTERM, _on_sigterm)

    logger.info(
        "Scheduler starting — %d job(s) registered",
        len(scheduler.get_jobs()),
    )
    try:
        scheduler.start()
    except KeyboardInterrupt:
        logger.info("Scheduler stopped")
