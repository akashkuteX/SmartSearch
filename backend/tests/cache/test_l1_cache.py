from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from backend.app.cache.l1_cache import L1Cache
from backend.app.models.cache import CachedEnrichment
from backend.app.models.query_plan import QueryExecutionPlan
from backend.app.models.query_understanding import (
    QueryIntent,
    QueryUnderstanding,
)


class FakeTimer:
    def __init__(self):
        self.current = 0.0

    def __call__(self):
        return self.current

    def advance(self, seconds):
        self.current += seconds


@pytest.fixture
def timer():
    return FakeTimer()


@pytest.fixture
def cache(timer):
    return L1Cache(
        maxsize=3,
        ttl=300,
        version="v1",
        timer=timer,
    )


def make_entry(query="wireless headphones", version="v1"):
    now = datetime.now(timezone.utc)

    return CachedEnrichment(
        normalized_query=query,
        version=version,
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
        ),
    )


# Test successful insertion and retrieval
def test_set_and_get(cache):
    entry = make_entry()

    assert cache.set("key1", entry)
    assert cache.get("key1") == entry


# Test missing key
def test_cache_miss(cache):
    assert cache.get("missing") is None


# Test entry replacement
def test_overwrite(cache):
    cache.set("key1", make_entry("headphones"))
    cache.set("key1", make_entry("keyboard"))

    assert cache.get("key1").normalized_query == "keyboard"
    assert cache.size() == 1


# Test entry deletion
def test_delete(cache):
    cache.set("key1", make_entry())

    assert cache.delete("key1")
    assert cache.get("key1") is None


# Test deletion of missing key
def test_delete_missing(cache):
    assert not cache.delete("missing")


# Test clearing the cache
def test_clear(cache):
    cache.set("key1", make_entry())
    cache.set("key2", make_entry())

    cache.clear()

    assert cache.size() == 0


# Test cache size
def test_size(cache):
    assert cache.size() == 0

    cache.set("key1", make_entry())
    cache.set("key2", make_entry())

    assert cache.size() == 2


# Test entry before TTL expiration
def test_before_ttl_expiration(cache, timer):
    cache.set("key1", make_entry())

    timer.advance(299)

    assert cache.get("key1") is not None


# Test TTL expiration boundary
def test_ttl_expiration(cache, timer):
    cache.set("key1", make_entry())

    timer.advance(300)

    assert cache.get("key1") is None
    assert cache.size() == 0


# Ensure reads do not extend TTL
def test_read_does_not_extend_ttl(cache, timer):
    cache.set("key1", make_entry())

    timer.advance(200)
    assert cache.get("key1") is not None

    timer.advance(100)
    assert cache.get("key1") is None


# Test LRU eviction
def test_lru_eviction(cache):
    cache.set("key1", make_entry())
    cache.set("key2", make_entry())
    cache.set("key3", make_entry())

    cache.set("key4", make_entry())

    assert cache.get("key1") is None
    assert cache.get("key4") is not None
    assert cache.size() == 3


# Ensure recently accessed entries survive eviction
def test_lru_access_order(cache):
    cache.set("key1", make_entry())
    cache.set("key2", make_entry())
    cache.set("key3", make_entry())

    cache.get("key1")
    cache.set("key4", make_entry())

    assert cache.get("key1") is not None
    assert cache.get("key2") is None
    assert cache.size() == 3


# Reject expired entries during insertion
def test_reject_expired_entry(cache):
    entry = make_entry()
    now = datetime.now(timezone.utc)

    entry.created_at = now - timedelta(hours=2)
    entry.expires_at = now - timedelta(hours=1)

    assert not cache.set("key1", entry)
    assert cache.size() == 0


# Enforce absolute expiration independently of local TTL
def test_absolute_expiration(cache, monkeypatch):
    cache.set("key1", make_entry())

    monkeypatch.setattr(
        CachedEnrichment,
        "is_expired",
        lambda self: True,
    )

    assert cache.get("key1") is None
    assert cache.size() == 0


# Reject incompatible cache versions
def test_reject_wrong_version(cache):
    entry = make_entry(version="v2")

    assert not cache.set("key1", entry)
    assert cache.get("key1") is None


# Ensure version changes invalidate existing entries
def test_version_change(cache):
    cache.set("key1", make_entry())

    cache.version = "v2"

    assert cache.get("key1") is None


# Protect cached state during insertion
def test_set_mutation_protection(cache):
    entry = make_entry()

    cache.set("key1", entry)

    entry.understanding.product_type = "keyboard"

    stored = cache.get("key1")

    assert stored.understanding.product_type == "headphones"


# Protect cached state during retrieval
def test_get_mutation_protection(cache):
    cache.set("key1", make_entry())

    retrieved = cache.get("key1")
    retrieved.understanding.product_type = "keyboard"

    stored = cache.get("key1")

    assert stored.understanding.product_type == "headphones"


# Reject invalid cache capacity
@pytest.mark.parametrize("maxsize", [0, -1])
def test_invalid_capacity(maxsize):
    with pytest.raises(ValueError):
        L1Cache(maxsize=maxsize)


# Reject invalid TTL
@pytest.mark.parametrize("ttl", [0, -1])
def test_invalid_ttl(ttl):
    with pytest.raises(ValueError):
        L1Cache(ttl=ttl)


# Reject invalid cache versions
@pytest.mark.parametrize("version", ["", "   "])
def test_invalid_version(version):
    with pytest.raises(ValueError):
        L1Cache(version=version)


# Test concurrent reads and writes
def test_concurrent_access():
    cache = L1Cache(maxsize=100, ttl=300)

    def worker(index):
        key = f"key-{index}"
        entry = make_entry()

        assert cache.set(key, entry)
        assert cache.get(key) == entry

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(worker, range(100)))

    assert cache.size() == 100


# Test capacity under concurrent writes
def test_concurrent_capacity():
    cache = L1Cache(maxsize=10, ttl=300)

    def worker(index):
        cache.set(f"key-{index}", make_entry())

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(worker, range(100)))

    assert cache.size() == 10