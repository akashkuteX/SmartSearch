from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from backend.app.cache.cache_manager import CacheManager
from backend.app.models.cache import (
    CachedEnrichment,
    CacheLookupResult,
    CacheTier,
)
from backend.app.models.search import SearchRequest
from backend.app.models.query_understanding import (
    QueryUnderstanding,
    QueryIntent,
)
from backend.app.models.query_plan import QueryExecutionPlan


@pytest.fixture
def manager():
    l1 = Mock()
    l2 = Mock()
    semantic = Mock()

    l1.get.return_value = None
    l2.get.return_value = None

    semantic.get.return_value = CacheLookupResult(
        tier=CacheTier.MISS
    )

    return CacheManager(l1, l2, semantic)


@pytest.fixture
def req():
    return SearchRequest(query="wireless headphones")


@pytest.fixture
def entry(req):
    now = datetime.now(timezone.utc)

    return CachedEnrichment(
        normalized_query=req.query,
        version="v1",
        created_at=now,
        expires_at=now + timedelta(hours=1),
        understanding=QueryUnderstanding(
            original_query=req.query,
            rewritten_query=req.query,
            intent=QueryIntent.PRODUCT_SEARCH,
            product_type="headphones",
        ),
        execution_plan=QueryExecutionPlan(
            original_query=req.query,
            search_query=req.query,
            intent=QueryIntent.PRODUCT_SEARCH,
            strategy="hybrid",
            filters=req.filters,
        ),
    )


def test_l1_hit(manager, req, entry):
    manager.l1.get.return_value = entry

    result = manager.get(req)

    assert result.tier == CacheTier.L1

    manager.l2.get.assert_not_called()
    manager.semantic.get.assert_not_called()


def test_l2_hit(manager, req, entry):
    manager.l2.get.return_value = entry

    result = manager.get(req)

    assert result.tier == CacheTier.L2

    manager.l1.set.assert_called_once()
    manager.semantic.get.assert_not_called()


def test_semantic_hit(manager, entry):
    manager.semantic.get.return_value = CacheLookupResult(
        tier=CacheTier.SEMANTIC,
        entry=entry,
        similarity=0.95,
    )

    request = SearchRequest(
        query="find me wireless headphones"
    )

    result = manager.get(request)

    assert result.tier == CacheTier.SEMANTIC
    assert result.similarity == 0.95

    manager.l1.set.assert_called_once()
    manager.l2.set.assert_called_once()


def test_complete_miss(manager, req):
    assert manager.get(req).tier == CacheTier.MISS


def test_disabled_cache(manager, req):
    manager.enabled = False

    assert manager.get(req).tier == CacheTier.MISS

    manager.l1.get.assert_not_called()
    manager.l2.get.assert_not_called()
    manager.semantic.get.assert_not_called()


def test_empty_query(manager):
    assert manager.get(
        SearchRequest(query="")
    ).tier == CacheTier.MISS

    manager.l1.get.assert_not_called()


def test_l1_failure(manager, req, entry):
    manager.l1.get.side_effect = RuntimeError()
    manager.l2.get.return_value = entry

    assert manager.get(req).tier == CacheTier.L2


def test_all_tiers_fail(manager, req):
    manager.l1.get.side_effect = RuntimeError()
    manager.l2.get.side_effect = RuntimeError()
    manager.semantic.get.side_effect = RuntimeError()

    assert manager.get(req).tier == CacheTier.MISS


def test_rebinding(manager, entry):
    request = SearchRequest(
        query="find me wireless headphones"
    )

    result = manager.rebind(entry, request)

    assert result.understanding.original_query == request.query
    assert result.execution_plan.original_query == request.query
    assert result.execution_plan.search_query == request.query
    assert result.normalized_query == request.query

    assert entry.understanding.original_query == (
        "wireless headphones"
    )


def test_expiration_preservation(manager, req, entry):
    manager.l2.get.return_value = entry

    result = manager.get(req)

    assert result.entry.expires_at == entry.expires_at
    assert result.entry.created_at == entry.created_at


def test_mutation_isolation(manager, req, entry):
    manager.l1.get.return_value = entry

    result = manager.get(req)
    result.entry.understanding.product_type = "changed"

    assert entry.understanding.product_type == "headphones"


def test_expired_entry(manager, req, entry):
    entry.expires_at = (
        datetime.now(timezone.utc) - timedelta(seconds=1)
    )

    manager.l1.get.return_value = entry

    assert manager.get(req).tier == CacheTier.MISS


def test_wrong_version(manager, req, entry):
    entry.version = "v0"
    manager.l1.get.return_value = entry

    assert manager.get(req).tier == CacheTier.MISS


def test_incompatible_semantic_entry(manager, entry):
    manager.semantic.get.return_value = CacheLookupResult(
        tier=CacheTier.SEMANTIC,
        entry=entry,
        similarity=0.99,
    )

    request = SearchRequest(query="wired headphones")

    assert manager.get(request).tier == CacheTier.MISS

    manager.l1.set.assert_not_called()
    manager.l2.set.assert_not_called()


def test_store_all_tiers(manager, req, entry):
    assert manager.store(
        req,
        entry.understanding,
        entry.execution_plan,
    )

    manager.l1.set.assert_called_once()
    manager.l2.set.assert_called_once()
    manager.semantic.set.assert_called_once()


def test_store_unknown_intent(manager, req, entry):
    entry.understanding.intent = QueryIntent.UNKNOWN

    assert not manager.store(
        req,
        entry.understanding,
        entry.execution_plan,
    )

    manager.l1.set.assert_not_called()


def test_store_partial_enrichment(manager, req, entry):
    assert not manager.store(
        req,
        entry.understanding,
        None,
    )

    manager.l1.set.assert_not_called()


def test_store_failure_isolation(manager, req, entry):
    manager.l1.set.side_effect = RuntimeError()
    manager.l2.set.return_value = True

    assert manager.store(
        req,
        entry.understanding,
        entry.execution_plan,
    )

    manager.semantic.set.assert_called_once()


def test_store_disabled(manager, req, entry):
    manager.enabled = False

    assert not manager.store(
        req,
        entry.understanding,
        entry.execution_plan,
    )

    manager.l1.set.assert_not_called()


def test_store_ttl(manager, req, entry):
    manager.store(
        req,
        entry.understanding,
        entry.execution_plan,
    )

    stored = manager.l1.set.call_args.args[1]

    assert (
        stored.expires_at - stored.created_at
    ).total_seconds() == 86400