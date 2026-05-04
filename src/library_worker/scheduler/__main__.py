"""Entry point: python -m library_worker.scheduler"""

import logging
from library_worker.config import Settings
from library_worker.scheduler.runner import run

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)

run(Settings())
