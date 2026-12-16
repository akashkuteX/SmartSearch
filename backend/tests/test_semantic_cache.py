from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import pytest
from opensearchpy.exceptions import ConnectionError

from backend.app.cache.semantic_cache import SemanticCache
from backend.app.cache.semantic_cache_client import (
    create_semantic_cache_client,
)
from backend.app.models.cache import CachedEnrichment, CacheTier
from backend.app.models.query_understanding import (
    QueryUnderstanding,
    QueryIntent,
)
from backend.app.models.query_plan import QueryExecutionPlan
from backend.app.models.search import SearchRequest, SearchFilters


VECTOR = [1.0, 0.0] + [0.0] * 382


@pytest.fixture
def cache():
    client = Mock()
    embedder = Mock()
    embedder.embed_query.return_value = VECTOR.copy()

    return SemanticCache(
        client=client,
        embedder=embedder,
        version="v1",
        threshold=0.90,
    )


@pytest.fixture
def request_data():
    return SearchRequest(query="wireless headphones")


@pytest.fixture
def entry(request_data):
    now = datetime.now(timezone.utc)
    query = request_data.query

    return CachedEnrichment(
        normalized_query=query,
        version="v1",
        created_at=now,
        expires_at=now + timedelta(hours=1),
        understanding=QueryUnderstanding(
            original_query=query,
            rewritten_query=query,
            intent=QueryIntent.PRODUCT_SEARCH,
            product_type="headphones",
        ),
        execution_plan=QueryExecutionPlan(
            original_query=query,
            search_query=query,
            intent=QueryIntent.PRODUCT_SEARCH,
            strategy="hybrid",
            filters=request_data.filters,
        ),
    )


def make_hit(cache, request_data, entry, vector=None):
    return {
        "_source": {
            "cache_key": cache.key_builder.build(request_data),
            "normalized_query": entry.normalized_query,
            "version": entry.version,
            "constraint_signature": cache.signature.build(request_data),
            "embedding": (
                vector if vector is not None else VECTOR.copy()
            ),
            "payload": entry.model_dump(mode="json"),
        }
    }


def set_hits(cache, hits):
    cache.client.search.return_value = {
        "hits": {"hits": hits}
    }


def expire(entry):
    now = datetime.now(timezone.utc)

    return entry.model_copy(
        update={
            "created_at": now - timedelta(hours=2),
            "expires_at": now - timedelta(hours=1),
        }
    )


# Verify empty search results
def test_cache_miss(cache, request_data):
    set_hits(cache, [])

    result = cache.get(request_data)

    assert result.tier == CacheTier.MISS
    assert result.entry is None


# Verify compatible semantic hit
def test_semantic_hit(cache, request_data, entry):
    set_hits(cache, [make_hit(cache, request_data, entry)])

    result = cache.get(
        SearchRequest(query="find me wireless headphones")
    )

    assert result.tier == CacheTier.SEMANTIC
    assert result.entry == entry
    assert result.similarity == pytest.approx(1.0)


# Reject incompatible constraints
def test_constraint_mismatch(cache, request_data, entry):
    set_hits(cache, [make_hit(cache, request_data, entry)])

    result = cache.get(
        SearchRequest(query="wired headphones")
    )

    assert result.tier == CacheTier.MISS


# Reject low similarity
def test_low_similarity(cache, request_data, entry):
    hit = make_hit(
        cache,
        request_data,
        entry,
        vector=[0.0, 1.0] + [0.0] * 382,
    )

    set_hits(cache, [hit])

    assert cache.get(request_data).tier == CacheTier.MISS


# Reject expired entries
def test_expired_entry(cache, request_data, entry):
    set_hits(
        cache,
        [make_hit(cache, request_data, expire(entry))],
    )

    assert cache.get(request_data).tier == CacheTier.MISS


# Reject outdated versions
def test_version_mismatch(cache, request_data, entry):
    outdated = entry.model_copy(update={"version": "v0"})

    set_hits(
        cache,
        [make_hit(cache, request_data, outdated)],
    )

    assert cache.get(request_data).tier == CacheTier.MISS


# Reject incompatible strategies
def test_strategy_mismatch(cache, request_data, entry):
    set_hits(cache, [make_hit(cache, request_data, entry)])

    result = cache.get(request_data, strategy="keyword")

    assert result.tier == CacheTier.MISS


# Reject incompatible explicit filters
def test_filter_mismatch(cache, request_data, entry):
    set_hits(cache, [make_hit(cache, request_data, entry)])

    request = SearchRequest(
        query=request_data.query,
        filters=SearchFilters(in_stock=True),
    )

    assert cache.get(request).tier == CacheTier.MISS


# Reject inconsistent payload constraints
def test_payload_constraint_mismatch(cache, request_data, entry):
    hit = make_hit(cache, request_data, entry)

    hit["_source"]["payload"]["execution_plan"]["filters"][
        "in_stock"
    ] = True

    set_hits(cache, [hit])

    assert cache.get(request_data).tier == CacheTier.MISS


# Reject inconsistent payload strategy
def test_payload_strategy_mismatch(cache, request_data, entry):
    hit = make_hit(cache, request_data, entry)

    hit["_source"]["payload"]["execution_plan"][
        "strategy"
    ] = "keyword"

    set_hits(cache, [hit])

    assert cache.get(request_data).tier == CacheTier.MISS


# Reject inconsistent payload version
def test_payload_version_mismatch(cache, request_data, entry):
    hit = make_hit(cache, request_data, entry)
    hit["_source"]["payload"]["version"] = "v0"

    set_hits(cache, [hit])

    assert cache.get(request_data).tier == CacheTier.MISS


# Reject malformed payloads
def test_invalid_payload(cache, request_data, entry):
    hit = make_hit(cache, request_data, entry)
    hit["_source"]["payload"] = {"invalid": True}

    set_hits(cache, [hit])

    assert cache.get(request_data).tier == CacheTier.MISS


# Skip malformed candidates
def test_skip_invalid_candidate(cache, request_data, entry):
    set_hits(
        cache,
        [
            {"_source": {}},
            make_hit(cache, request_data, entry),
        ],
    )

    assert cache.get(request_data).tier == CacheTier.SEMANTIC


# Select highest cosine similarity
def test_best_candidate(cache, request_data, entry):
    first = make_hit(
        cache,
        request_data,
        entry,
        vector=[0.95, 0.3122499] + [0.0] * 382,
    )

    second = make_hit(cache, request_data, entry)

    set_hits(cache, [first, second])

    result = cache.get(request_data)

    assert result.similarity == pytest.approx(1.0)


# Verify search filters
def test_search_filters(cache, request_data):
    set_hits(cache, [])

    cache.get(request_data)

    body = cache.client.search.call_args.kwargs["body"]
    knn = body["query"]["knn"]["embedding"]
    filters = knn["filter"]["bool"]["filter"]

    assert knn["k"] == 5
    assert knn["vector"] == VECTOR
    assert {"term": {"version": "v1"}} in filters

    assert {
        "term": {
            "constraint_signature": cache.signature.build(request_data)
        }
    } in filters

    assert {
        "range": {"expires_at": {"gt": "now"}}
    } in filters


# Skip empty queries
@pytest.mark.parametrize("query", ["", "   "])
def test_empty_query(cache, query):
    result = cache.get(SearchRequest(query=query))

    assert result.tier == CacheTier.MISS

    cache.embedder.embed_query.assert_not_called()
    cache.client.search.assert_not_called()


# Handle OpenSearch failure
def test_search_failure(cache, request_data):
    cache.client.search.side_effect = ConnectionError(
        "N/A", "Connection failed"
    )

    assert cache.get(request_data).tier == CacheTier.MISS


# Handle embedding failure
def test_embedding_failure(cache, request_data):
    cache.embedder.embed_query.side_effect = RuntimeError(
        "Embedding failed"
    )

    assert cache.get(request_data).tier == CacheTier.MISS

    cache.client.search.assert_not_called()


# Verify successful writes
@pytest.mark.parametrize("result", ["created", "updated"])
def test_cache_write(cache, request_data, entry, result):
    cache.client.index.return_value = {"result": result}

    assert cache.set(request_data, entry)

    arguments = cache.client.index.call_args.kwargs
    document = arguments["body"]

    assert arguments["index"] == cache.index_name
    assert arguments["id"] == cache.key_builder.build(request_data)
    assert arguments["refresh"] is False

    assert document["version"] == "v1"
    assert document["embedding"] == VECTOR
    assert document["normalized_query"] == entry.normalized_query
    assert document["payload"] == entry.model_dump(mode="json")
    assert document["created_at"] == entry.created_at.isoformat()
    assert document["expires_at"] == entry.expires_at.isoformat()

    assert (
        document["constraint_signature"]
        == cache.signature.build(request_data)
    )


# Reject unsuccessful writes
def test_unsuccessful_write(cache, request_data, entry):
    cache.client.index.return_value = {"result": "noop"}

    assert not cache.set(request_data, entry)


# Reject expired writes
def test_expired_write(cache, request_data, entry):
    assert not cache.set(request_data, expire(entry))

    cache.client.index.assert_not_called()


# Reject outdated writes
def test_outdated_write(cache, request_data, entry):
    outdated = entry.model_copy(update={"version": "v0"})

    assert not cache.set(request_data, outdated)

    cache.client.index.assert_not_called()


# Reject mismatched strategies
def test_write_strategy_mismatch(cache, request_data, entry):
    assert not cache.set(
        request_data,
        entry,
        strategy="keyword",
    )

    cache.client.index.assert_not_called()


# Reject mismatched filters
def test_write_filter_mismatch(cache, request_data, entry):
    request = SearchRequest(
        query=request_data.query,
        filters=SearchFilters(in_stock=True),
    )

    assert not cache.set(request, entry)

    cache.client.index.assert_not_called()


# Reject mismatched queries
def test_write_query_mismatch(cache, entry):
    request = SearchRequest(query="wired headphones")

    assert not cache.set(request, entry)

    cache.client.index.assert_not_called()


# Reject mismatched normalized queries
def test_write_normalized_query_mismatch(
    cache, request_data, entry
):
    invalid = entry.model_copy(
        update={"normalized_query": "different query"}
    )

    assert not cache.set(request_data, invalid)

    cache.client.index.assert_not_called()


# Handle write failures
def test_write_failure(cache, request_data, entry):
    cache.client.index.side_effect = ConnectionError(
        "N/A", "Connection failed"
    )

    assert not cache.set(request_data, entry)


# Handle embedding failure during writes
def test_write_embedding_failure(cache, request_data, entry):
    cache.embedder.embed_query.side_effect = RuntimeError(
        "Embedding failed"
    )

    assert not cache.set(request_data, entry)

    cache.client.index.assert_not_called()


# Verify cosine calculations
@pytest.mark.parametrize(
    "first,second,expected",
    [
        ([1.0, 0.0], [1.0, 0.0], 1.0),
        ([1.0, 0.0], [0.0, 1.0], 0.0),
        ([1.0, 0.0], [-1.0, 0.0], -1.0),
        ([2.0, 0.0], [5.0, 0.0], 1.0),
        ([0.0, 0.0], [1.0, 0.0], -1.0),
        ([1.0], [1.0, 0.0], -1.0),
        ([], [], -1.0),
        ([float("nan"), 0.0], [1.0, 0.0], -1.0),
    ],
)
def test_cosine_similarity(first, second, expected):
    assert SemanticCache.cosine_similarity(
        first, second
    ) == pytest.approx(expected)


# Reject invalid thresholds
@pytest.mark.parametrize("threshold", [-0.1, 1.1])
def test_invalid_threshold(threshold):
    with pytest.raises(ValueError):
        SemanticCache(
            client=Mock(),
            embedder=Mock(),
            threshold=threshold,
        )


# Verify lightweight client configuration
def test_semantic_cache_client():
    with patch(
        "backend.app.cache.semantic_cache_client.OpenSearch"
    ) as client:

        create_semantic_cache_client()

        arguments = client.call_args.kwargs

        assert arguments["timeout"] == 0.5
        assert arguments["max_retries"] == 0
        assert arguments["retry_on_timeout"] is False
        assert arguments["http_compress"] is True