import asyncio

from unittest.mock import Mock

import pytest

from backend.app.cache.refresh_service import (
    CacheRefreshService,
)


@pytest.mark.parametrize("interval", [0, -1, -10])
def test_invalid_interval(interval):
    with pytest.raises(ValueError):
        CacheRefreshService(
            preloader=Mock(),
            interval=interval,
        )


def test_default_interval():
    service = CacheRefreshService(Mock())

    assert service.interval == 300


def test_stop_signal():
    service = CacheRefreshService(Mock())

    service.stop()

    assert service.stop_event.is_set()


def test_graceful_shutdown():

    async def scenario():
        preloader = Mock()

        service = CacheRefreshService(
            preloader,
            interval=300,
        )

        task = asyncio.create_task(service.run())

        service.stop()

        await asyncio.wait_for(task, timeout=2)

        preloader.preload.assert_not_called()

    asyncio.run(scenario())


def test_periodic_refresh():

    async def scenario():
        refreshed = asyncio.Event()
        loop = asyncio.get_running_loop()

        preloader = Mock()

        def preload():
            loop.call_soon_threadsafe(refreshed.set)
            return 1

        preloader.preload.side_effect = preload

        service = CacheRefreshService(
            preloader,
            interval=0.01,
        )

        task = asyncio.create_task(service.run())

        try:
            await asyncio.wait_for(
                refreshed.wait(),
                timeout=2,
            )

        finally:
            service.stop()
            await asyncio.wait_for(task, timeout=2)

        preloader.preload.assert_called()

    asyncio.run(scenario())