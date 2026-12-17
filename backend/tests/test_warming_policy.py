from datetime import datetime, timedelta, timezone

import pytest

from backend.app.models.analytics import HotQuery
from backend.app.models.search import SearchFilters
from backend.app.offline.warming_policy import (
    CacheWarmingPolicy,
)


NOW = datetime.now(timezone.utc)


def make_query(key, frequency=10, age=0):
    return HotQuery(
        query_key=key,
        query=key,
        filters=SearchFilters(),
        strategy="hybrid",
        frequency=frequency,
        enriched_count=0,
        average_latency_ms=100,
        last_searched_at=NOW - timedelta(seconds=age),
    )


def test_empty_queries():
    plan = CacheWarmingPolicy().build([])

    assert plan.l1 == []
    assert plan.l2 == []
    assert plan.semantic == []


def test_single_query():
    query = make_query("headphones")

    plan = CacheWarmingPolicy().build([query])

    assert plan.l1 == [query]
    assert plan.l2 == [query]
    assert plan.semantic == [query]


def test_default_ratios():
    queries = [
        make_query(str(i), frequency=i + 1)
        for i in range(100)
    ]

    plan = CacheWarmingPolicy().build(queries)

    assert len(plan.l1) == 5
    assert len(plan.l2) == 20
    assert len(plan.semantic) == 100


def test_small_workload_rounds_up():
    queries = [
        make_query(str(i))
        for i in range(3)
    ]

    plan = CacheWarmingPolicy().build(queries)

    assert len(plan.l1) == 1
    assert len(plan.l2) == 1
    assert len(plan.semantic) == 3


def test_frequency_ranking():
    queries = [
        make_query("power bank", 2),
        make_query("headphones", 6),
        make_query("laptop", 4),
    ]

    plan = CacheWarmingPolicy().build(queries)

    assert [
        query.query for query in plan.semantic
    ] == [
        "headphones",
        "laptop",
        "power bank",
    ]


def test_recency_breaks_frequency_tie():
    queries = [
        make_query("older", age=100),
        make_query("newer", age=10),
    ]

    plan = CacheWarmingPolicy().build(queries)

    assert plan.semantic[0].query == "newer"


def test_key_breaks_remaining_tie():
    queries = [
        make_query("b"),
        make_query("a"),
    ]

    plan = CacheWarmingPolicy().build(queries)

    assert plan.semantic[0].query == "a"


def test_custom_ratios():
    queries = [
        make_query(str(i))
        for i in range(100)
    ]

    policy = CacheWarmingPolicy(
        l1_ratio=0.10,
        l2_ratio=0.30,
    )

    plan = policy.build(queries)

    assert len(plan.l1) == 10
    assert len(plan.l2) == 30


def test_nested_tiers():
    queries = [
        make_query(str(i), frequency=i + 1)
        for i in range(100)
    ]

    plan = CacheWarmingPolicy().build(queries)

    l1 = {query.query_key for query in plan.l1}
    l2 = {query.query_key for query in plan.l2}
    semantic = {
        query.query_key for query in plan.semantic
    }

    assert l1 <= l2 <= semantic


def test_input_order_is_preserved():
    queries = [
        make_query("low", 1),
        make_query("high", 100),
    ]

    original = queries.copy()

    CacheWarmingPolicy().build(queries)

    assert queries == original


@pytest.mark.parametrize(
    "l1_ratio,l2_ratio",
    [
        (0, 0.20),
        (-0.05, 0.20),
        (0.30, 0.20),
        (0.05, 1.10),
        (0.05, 0),
        (0.05, -0.20),
    ],
)
def test_invalid_ratios(l1_ratio, l2_ratio):
    with pytest.raises(ValueError):
        CacheWarmingPolicy(
            l1_ratio=l1_ratio,
            l2_ratio=l2_ratio,
        )