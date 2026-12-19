from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from backend.app.models.analytics import HotQuery
from backend.app.models.search import SearchFilters
from backend.app.cache.l1_preloader import L1Preloader


def make_query():
    return HotQuery(
        query_key="headphones-key",
        query="wireless headphones",
        filters=SearchFilters(),
        strategy="hybrid",
        frequency=10,
        enriched_count=0,
        average_latency_ms=100,
        last_searched_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def preloader():
    manager = Mock()
    manifest = Mock()

    manager.enabled = True
    manager.valid.return_value = True
    manager.key_builder.build.return_value = "cache-key"

    manifest.load.return_value = [make_query()]

    manager.safe_call.side_effect = [
        Mock(),
        True,
    ]

    return L1Preloader(manager, manifest)


def test_successful_preload(preloader):
    assert preloader.preload() == 1

    preloader.cache_manager.rebind.assert_called_once()


def test_disabled_cache(preloader):
    preloader.cache_manager.enabled = False

    assert preloader.preload() == 0

    preloader.manifest.load.assert_not_called()


def test_missing_l1(preloader):
    preloader.cache_manager.l1 = None

    assert preloader.preload() == 0


def test_missing_l2(preloader):
    preloader.cache_manager.l2 = None

    assert preloader.preload() == 0


def test_empty_manifest(preloader):
    preloader.manifest.load.return_value = []

    assert preloader.preload() == 0


def test_invalid_cached_entry(preloader):
    preloader.cache_manager.valid.return_value = False

    assert preloader.preload() == 0

    preloader.cache_manager.rebind.assert_not_called()


def test_failed_l1_write(preloader):
    preloader.cache_manager.safe_call.side_effect = [
        Mock(),
        False,
    ]

    assert preloader.preload() == 0


def test_cache_read_exception(preloader):
    preloader.cache_manager.safe_call.side_effect = (
        RuntimeError("Redis unavailable")
    )

    assert preloader.preload() == 0


def test_no_semantic_lookup(preloader):
    preloader.preload()

    preloader.cache_manager.semantic.get.assert_not_called()


def test_missing_cache_manager():
    preloader = L1Preloader(None)

    assert preloader.preload() == 0