
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, create_autospec

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.search import router
from backend.app.api.dependencies import (
    get_keyword_service,
    get_semantic_service,
    get_hybrid_service,
    get_query_understanding_service,
    get_query_planning_service,
    get_cache_manager,
)
from backend.app.cache.cache_manager import CacheManager
from backend.app.models.cache import (
    CachedEnrichment,
    CacheLookupResult,
    CacheTier,
)
from backend.app.models.search import SearchResponse
from backend.app.models.query_understanding import (
    QueryUnderstanding,
    QueryIntent,
)
from backend.app.search.query_plan_builder import QueryPlanBuilder


@pytest.fixture
def api():
    app = FastAPI()
    app.include_router(router)

    search = Mock()
    understanding = Mock()
    planning = Mock()

    # Enforce the actual cache manager interface
    cache = create_autospec(
        CacheManager,
        instance=True,
    )

    cache.enabled = True

    cache.get.return_value = CacheLookupResult(
        tier=CacheTier.MISS
    )

    cache.store.return_value = True

    # Generate baseline search results
    def retrieve(request):
        return SearchResponse(
            query=request.query,
            results=[],
            total=0,
            page=request.page,
            page_size=request.page_size,
            total_pages=0,
            took_ms=10,
            mode="hybrid",
        )

    # Generate deterministic query understanding
    def understand(query):
        return QueryUnderstanding(
            original_query=query,
            rewritten_query=query,
            intent=QueryIntent.PRODUCT_SEARCH,
            product_type="headphones",
        )

    search.search.side_effect = retrieve
    understanding.understand.side_effect = understand
    planning.plan.side_effect = QueryPlanBuilder().build

    app.dependency_overrides.update({
        get_keyword_service: lambda: search,
        get_semantic_service: lambda: search,
        get_hybrid_service: lambda: search,
        get_query_understanding_service: lambda: understanding,
        get_query_planning_service: lambda: planning,
        get_cache_manager: lambda: cache,
    })

    with TestClient(app) as client:
        yield client, search, understanding, planning, cache


def execute(client, **kwargs):
    params = {
        "q": "wireless headphones",
        "mode": "hybrid",
        "enrich": True,
    }

    params.update(kwargs)

    response = client.get(
        "/v1/search",
        params=params,
    )

    assert response.status_code == 200

    return response.json()


# Preserve baseline search behavior
def test_cache_skipped_without_enrichment(api):
    client, search, understanding, planning, cache = api

    result = execute(client, enrich=False)

    assert result["cache_tier"] is None
    assert result["execution_plan"] is None

    search.search.assert_called_once()
    cache.get.assert_not_called()
    cache.store.assert_not_called()
    understanding.understand.assert_not_called()
    planning.plan.assert_not_called()


# Generate enrichment on cache miss
def test_cache_miss(api):
    client, search, understanding, planning, cache = api

    result = execute(client)

    assert result["cache_tier"] == "miss"
    assert result["execution_plan"] is not None
    assert result["query_understanding"] is not None

    cache.get.assert_called_once()
    cache.store.assert_called_once()
    understanding.understand.assert_called_once()
    planning.plan.assert_called_once()

    arguments = cache.store.call_args.kwargs

    assert arguments["strategy"] == "hybrid"
    assert arguments["request"].query == "wireless headphones"
    assert arguments["execution_plan"] is not None


# Skip LLM calls on every cache hit
@pytest.mark.parametrize(
    "tier",
    [CacheTier.L1, CacheTier.L2, CacheTier.SEMANTIC],
)
def test_cache_hit(api, tier):
    client, search, understanding, planning, cache = api

    generated = execute(client)

    arguments = cache.store.call_args.kwargs

    now = datetime.now(timezone.utc)

    entry = CachedEnrichment(
        normalized_query="wireless headphones",
        version="v1",
        created_at=now,
        expires_at=now + timedelta(hours=1),
        understanding=arguments["understanding"],
        execution_plan=arguments["execution_plan"],
    )

    cache.get.return_value = CacheLookupResult(
        tier=tier,
        entry=entry,
        similarity=(
            0.95 if tier == CacheTier.SEMANTIC else None
        ),
    )

    understanding.reset_mock()
    planning.reset_mock()
    cache.store.reset_mock()
    search.reset_mock()

    result = execute(client)

    assert result["cache_tier"] == tier.value

    assert (
        result["execution_plan"]
        == generated["execution_plan"]
    )

    assert (
        result["query_understanding"]
        == generated["query_understanding"]
    )

    if tier == CacheTier.SEMANTIC:
        assert result["cache_similarity"] == 0.95
    else:
        assert result["cache_similarity"] is None

    search.search.assert_called_once()
    understanding.understand.assert_not_called()
    planning.plan.assert_not_called()
    cache.store.assert_not_called()


# Preserve enrichment when caching is disabled
def test_cache_disabled(api):
    client, search, understanding, planning, cache = api

    cache.enabled = False

    result = execute(client)

    assert result["cache_tier"] is None
    assert result["execution_plan"] is not None

    cache.get.assert_not_called()
    cache.store.assert_not_called()
    understanding.understand.assert_called_once()


# Recover from cache lookup failures
def test_cache_lookup_failure(api):
    client, search, understanding, planning, cache = api

    cache.get.side_effect = RuntimeError(
        "Cache unavailable"
    )

    result = execute(client)

    assert result["cache_tier"] == "miss"
    assert result["execution_plan"] is not None

    understanding.understand.assert_called_once()
    cache.store.assert_called_once()


# Recover from cache write failures
def test_cache_write_failure(api):
    client, search, understanding, planning, cache = api

    cache.store.side_effect = RuntimeError(
        "Write failed"
    )

    result = execute(client)

    assert result["execution_plan"] is not None
    assert result["query_understanding"] is not None

    cache.store.assert_called_once()


# Avoid caching failed enrichment
def test_enrichment_failure(api):
    client, search, understanding, planning, cache = api

    planning.plan.side_effect = RuntimeError(
        "Planning failed"
    )

    result = execute(client)

    assert result["execution_plan"] is None
    assert result["query_understanding"] is not None

    cache.store.assert_not_called()


# Skip cache for empty queries
def test_empty_query(api):
    client, search, understanding, planning, cache = api

    result = execute(client, q="")

    assert result["cache_tier"] is None

    cache.get.assert_not_called()
    cache.store.assert_not_called()
    understanding.understand.assert_not_called()


# Skip cache when retrieval is degraded
def test_degraded_retrieval(api):
    client, search, understanding, planning, cache = api

    original = search.search.side_effect

    search.search.side_effect = lambda request: (
        original(request).model_copy(
            update={"degraded": True}
        )
    )

    result = execute(client)

    assert result["degraded"] is True
    assert result["cache_tier"] is None

    cache.get.assert_not_called()
    cache.store.assert_not_called()


# Preserve explicit request filters
def test_cache_receives_filters(api):
    client, search, understanding, planning, cache = api

    execute(
        client,
        max_price=2000,
        in_stock=True,
        brand="Sony",
    )

    request = cache.get.call_args.args[0]

    assert request.filters.max_price == 2000
    assert request.filters.in_stock is True
    assert request.filters.brand == "Sony"

    stored_request = cache.store.call_args.kwargs["request"]

    assert stored_request.filters == request.filters
