"""Background worker process: python -m app.worker. Run one or more alongside the API."""

import asyncio
import logging

from app.core.config import get_settings
from app.core.database import dispose_engine
from app.core.logging import configure_logging
from app.jobs.runner import run_once

logger = logging.getLogger("app.worker")


async def main() -> None:
    configure_logging()
    interval = get_settings().worker_interval_seconds
    logger.info("Worker started. Interval %d seconds.", interval)
    try:
        while True:
            report = await run_once()
            if any(count > 0 for count in report.values()):
                logger.info("Background run: %s", report)
            await asyncio.sleep(interval)
    finally:
        await dispose_engine()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
