#!/usr/bin/env python3
"""
Run batch processing once per day using the ``schedule`` library.

This process must stay running. Unlike system cron, nothing fires if the
script exits. Run in a terminal, tmux, or in the background, e.g.::

    nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &

Set SCHEDULE_AT in .env (default 01:00, 24h local time) to change the time.
Test with a time a few minutes ahead of now.
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

# Load .env next to this file
load_dotenv(Path(__file__).resolve().parent / ".env")

# Import after env is loaded
from batch_processor import run_batch_processing  # noqa: E402

import schedule  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def _job() -> None:
    try:
        run_batch_processing()
    except Exception:
        logger.exception("Scheduled run failed")


def main() -> None:
    at = os.environ.get("SCHEDULE_AT", "01:00").strip()
    if not at:
        at = "01:00"
    # schedule expects "HH:MM" (24h)
    schedule.every().day.at(at).do(_job)
    logger.info(
        "Scheduler running: daily at %s (local). Process must stay running. Next: %s",
        at,
        schedule.next_run(),
    )

    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Scheduler stopped")
        sys.exit(0)
