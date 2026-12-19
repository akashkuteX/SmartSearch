from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from backend.app.models.cache import (
    CachedEnrichment,
    CacheLookupResult,
    CacheTier,
)
from backend.app.models.query_plan import QueryExecutionPlan
from backend.app.models.query_understanding import (
    QueryIntent,
    QueryUnderstanding,
)


@pytest.fixture
def cache_data():
    now = datetime.now(timezone.utc)
    query = "wireless headphones"

    return {
        "normalized_query": query,
        "version": "v1",
        "created_at": now,
        "expires_at": now + timedelta(hours=1),
        "understanding": QueryUnderstanding(
            original_query=query,
            rewritten_query=query,
            intent=QueryIntent.PRODUCT_SEARCH,
            product_type="headphones",
        ),
        "execution_plan": QueryExecutionPlan(
            original_query=query,
            search_query=query,
            intent=QueryIntent.PRODUCT_SEARCH,
            strategy="hybrid",
        ),
    }


@pytest.fixture
def entry(cache_data):
    return CachedEnrichment(**cache_data)


# Test valid entry creation
def test_valid_entry(entry):
    assert entry.version == "v1"
    assert entry.normalized_query == "wireless headphones"
    assert not entry.is_expired()


# Test JSON serialization and reconstruction
def test_json_round_trip(entry):
    serialized = entry.model_dump_json()
    restored = CachedEnrichment.model_validate_json(serialized)

    assert restored == entry


# Test expired entry
def test_expired_entry(cache_data):
    now = datetime.now(timezone.utc)
    cache_data["created_at"] = now - timedelta(hours=2)
    cache_data["expires_at"] = now - timedelta(hours=1)

    entry = CachedEnrichment(**cache_data)

    assert entry.is_expired()


# Reject invalid expiration windows
@pytest.mark.parametrize("offset", [0, -1])
def test_invalid_expiration(cache_data, offset):
    cache_data["expires_at"] = (
        cache_data["created_at"] + timedelta(seconds=offset)
    )

    with pytest.raises(ValidationError):
        CachedEnrichment(**cache_data)


# Reject timezone-naive timestamps
@pytest.mark.parametrize("field", ["created_at", "expires_at"])
def test_naive_timestamp(cache_data, field):
    cache_data[field] = cache_data[field].replace(tzinfo=None)

    with pytest.raises(ValidationError):
        CachedEnrichment(**cache_data)


# Reject inconsistent queries
def test_query_mismatch(cache_data):
    cache_data["execution_plan"] = (
        cache_data["execution_plan"].model_copy(
            update={"original_query": "gaming keyboard"}
        )
    )

    with pytest.raises(ValidationError):
        CachedEnrichment(**cache_data)


# Reject empty required fields
@pytest.mark.parametrize("field", ["normalized_query", "version"])
def test_empty_fields(cache_data, field):
    cache_data[field] = ""

    with pytest.raises(ValidationError):
        CachedEnrichment(**cache_data)


# Reject unexpected fields
def test_extra_fields(cache_data):
    cache_data["unexpected"] = "value"

    with pytest.raises(ValidationError):
        CachedEnrichment(**cache_data)


# Test exact cache hits
@pytest.mark.parametrize("tier", [CacheTier.L1, CacheTier.L2])
def test_exact_hit(entry, tier):
    result = CacheLookupResult(tier=tier, entry=entry)

    assert result.hit
    assert result.entry == entry
    assert result.similarity is None


# Test semantic cache hit
def test_semantic_hit(entry):
    result = CacheLookupResult(
        tier=CacheTier.SEMANTIC,
        entry=entry,
        similarity=0.95,
    )

    assert result.hit
    assert result.similarity == 0.95


# Test cache miss
def test_cache_miss():
    result = CacheLookupResult(tier=CacheTier.MISS)

    assert not result.hit
    assert result.entry is None


# Reject cache miss containing an entry
def test_miss_with_entry(entry):
    with pytest.raises(ValidationError):
        CacheLookupResult(
            tier=CacheTier.MISS,
            entry=entry,
        )


# Reject cache hits without entries
@pytest.mark.parametrize(
    "tier",
    [CacheTier.L1, CacheTier.L2, CacheTier.SEMANTIC],
)
def test_hit_without_entry(tier):
    with pytest.raises(ValidationError):
        CacheLookupResult(tier=tier)


# Require similarity for semantic hits
def test_semantic_without_similarity(entry):
    with pytest.raises(ValidationError):
        CacheLookupResult(
            tier=CacheTier.SEMANTIC,
            entry=entry,
        )


# Reject similarity on exact hits
@pytest.mark.parametrize("tier", [CacheTier.L1, CacheTier.L2])
def test_exact_hit_with_similarity(entry, tier):
    with pytest.raises(ValidationError):
        CacheLookupResult(
            tier=tier,
            entry=entry,
            similarity=0.95,
        )


# Reject similarity on cache miss
def test_miss_with_similarity():
    with pytest.raises(ValidationError):
        CacheLookupResult(
            tier=CacheTier.MISS,
            similarity=0.95,
        )


# Reject invalid cosine similarity values
@pytest.mark.parametrize("similarity", [-1.1, 1.1])
def test_invalid_similarity(entry, similarity):
    with pytest.raises(ValidationError):
        CacheLookupResult(
            tier=CacheTier.SEMANTIC,
            entry=entry,
            similarity=similarity,
        )