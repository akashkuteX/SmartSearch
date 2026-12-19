from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from backend.app.models.analytics import HotQuery
from backend.app.models.search import SearchFilters
from backend.app.models.cache import CacheTier
from backend.app.models.query_understanding import QueryIntent
from backend.app.offline.background_enrichment_worker import (
    BackgroundEnrichmentWorker,
)


def make_query(key="headphones", frequency=10):
    return HotQuery(
        query_key=key,
        query=key,
        filters=SearchFilters(),
        strategy="hybrid",
        frequency=frequency,
        enriched_count=0,
        average_latency_ms=100,
        last_searched_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def worker():
    understanding = Mock()
    planning = Mock()
    cache = Mock()

    understanding.understand.return_value.intent = (
        QueryIntent.PRODUCT_SEARCH
    )

    cache.get.return_value.hit = False
    cache.store.return_value = True

    return BackgroundEnrichmentWorker(
        understanding_service=understanding,
        planning_service=planning,
        cache_manager=cache,
    )


def test_successful_enrichment(worker):
    result = worker.enrich(make_query())

    assert result == "enriched"

    worker.understanding_service.understand.assert_called_once()
    worker.planning_service.plan.assert_called_once()
    worker.cache_manager.store.assert_called_once()


def test_unknown_intent(worker):
    worker.understanding_service.understand.return_value.intent = (
        QueryIntent.UNKNOWN
    )

    assert worker.enrich(make_query()) == "skipped"

    worker.planning_service.plan.assert_not_called()
    worker.cache_manager.store.assert_not_called()


def test_cache_write_failure(worker):
    worker.cache_manager.store.return_value = False

    assert worker.enrich(make_query()) == "failed"


def test_understanding_failure(worker):
    worker.understanding_service.understand.side_effect = (
        RuntimeError("LLM unavailable")
    )

    assert worker.enrich(make_query()) == "failed"


def test_planning_failure(worker):
    worker.planning_service.plan.side_effect = (
        RuntimeError("Planning unavailable")
    )

    assert worker.enrich(make_query()) == "failed"

    worker.cache_manager.store.assert_not_called()


def test_semantic_cache_hit(worker):
    worker.cache_manager.get.return_value.hit = True
    worker.cache_manager.get.return_value.tier = (
        CacheTier.SEMANTIC
    )

    result = worker.enrich(
        make_query(),
        {CacheTier.SEMANTIC},
    )

    assert result == "cached"

    worker.understanding_service.understand.assert_not_called()
    worker.cache_manager.store.assert_not_called()


def test_automatic_promotion_disabled(worker):
    worker.enrich(make_query())

    kwargs = worker.cache_manager.get.call_args.kwargs

    assert kwargs["promote"] is False


def test_selective_cache_writes(worker):
    worker.enrich(
        make_query(),
        {CacheTier.SEMANTIC},
    )

    kwargs = worker.cache_manager.store.call_args.kwargs

    assert kwargs["tiers"] == {CacheTier.SEMANTIC}


def test_empty_workload(worker):
    assert worker.run([]) == {
        "processed": 0,
        "enriched": 0,
        "cached": 0,
        "skipped": 0,
        "failed": 0,
    }


def test_batch_summary(worker):
    queries = [
        make_query("headphones", 6),
        make_query("laptop", 4),
        make_query("power bank", 2),
    ]

    worker.enrich = Mock(
        side_effect=["enriched", "cached", "failed"]
    )

    assert worker.run(queries) == {
        "processed": 3,
        "enriched": 1,
        "cached": 1,
        "skipped": 0,
        "failed": 1,
    }


def test_popularity_based_tier_selection(worker):
    queries = [
        make_query("power bank", 2),
        make_query("headphones", 6),
        make_query("laptop", 4),
    ]

    worker.enrich = Mock(return_value="enriched")

    worker.run(queries)

    calls = worker.enrich.call_args_list

    assert calls[0].args[0].query == "headphones"

    assert calls[0].args[1] == {
        CacheTier.L2,
        CacheTier.SEMANTIC,
    }

    assert calls[1].args[1] == {CacheTier.SEMANTIC}
    assert calls[2].args[1] == {CacheTier.SEMANTIC}


def test_semantic_hit_populates_redis(worker):
    cache = worker.cache_manager

    cache.get.return_value.hit = True
    cache.get.return_value.tier = CacheTier.SEMANTIC

    cache.valid.return_value = False
    cache.safe_call.side_effect = [None, True]

    result = worker.enrich(
        make_query(),
        {CacheTier.L2, CacheTier.SEMANTIC},
    )

    assert result == "cached"

    worker.understanding_service.understand.assert_not_called()

    assert cache.safe_call.call_count == 2


def test_failed_redis_population(worker):
    cache = worker.cache_manager

    cache.get.return_value.hit = True
    cache.get.return_value.tier = CacheTier.SEMANTIC

    cache.valid.return_value = False
    cache.safe_call.side_effect = [None, False]

    result = worker.enrich(
        make_query(),
        {CacheTier.L2, CacheTier.SEMANTIC},
    )

    assert result == "failed"