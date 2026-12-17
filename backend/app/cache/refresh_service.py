import asyncio
import logging

from starlette.concurrency import run_in_threadpool


logger = logging.getLogger(__name__)


class CacheRefreshService:

    def __init__(
        self,
        preloader,
        interval: int = 300,
    ):
        if interval <= 0:
            raise ValueError(
                "Refresh interval must be positive"
            )

        self.preloader = preloader
        self.interval = interval
        self.stop_event = asyncio.Event()

    async def run(self):

        logger.info("Cache refresh service started")

        while not self.stop_event.is_set():

            try:
                # Wait without blocking incoming requests
                await asyncio.wait_for(
                    self.stop_event.wait(),
                    timeout=self.interval,
                )

                break

            except asyncio.TimeoutError:
                pass

            try:
                # Refresh L1 from shared cache
                loaded = await run_in_threadpool(
                    self.preloader.preload
                )

                logger.info(
                    "Periodic L1 refresh: %s entries",
                    loaded,
                )

            except Exception:
                logger.exception(
                    "Periodic cache refresh failed"
                )

        logger.info("Cache refresh service stopped")

    def stop(self):
        self.stop_event.set()