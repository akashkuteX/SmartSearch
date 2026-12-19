from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from backend.app.storage import database
from backend.app.storage.query_analytics_repository import (
    QueryAnalyticsRepository,
)


@pytest.fixture
def repository(monkeypatch):
    pool = MagicMock()
    connection = pool.connection.return_value.__enter__.return_value

    connection.execute.return_value.fetchall.return_value = []

    monkeypatch.setattr(database, "pool", pool)

    return QueryAnalyticsRepository(), connection


def make_row():
    return {
        "query_key": "headphones-key",
        "query": "wireless headphones",
        "filters": {},
        "strategy": "hybrid",
        "frequency": 6,
        "enriched_count": 2,
        "average_latency_ms": 150.0,
        "last_searched_at": datetime.now(timezone.utc),
    }


def test_empty_results(repository):
    repo, connection = repository

    assert repo.get_hot_queries() == []


def test_valid_hot_query(repository):
    repo, connection = repository

    connection.execute.return_value.fetchall.return_value = [
        make_row()
    ]

    queries = repo.get_hot_queries()

    assert len(queries) == 1
    assert queries[0].query == "wireless headphones"
    assert queries[0].frequency == 6
    assert queries[0].enriched_count == 2


def test_multiple_queries(repository):
    repo, connection = repository

    first = make_row()
    second = make_row()

    second["query_key"] = "laptop-key"
    second["query"] = "gaming laptop"
    second["frequency"] = 4

    connection.execute.return_value.fetchall.return_value = [
        first,
        second,
    ]

    queries = repo.get_hot_queries()

    assert len(queries) == 2
    assert queries[0].frequency == 6
    assert queries[1].frequency == 4


def test_query_parameters(repository):
    repo, connection = repository

    repo.get_hot_queries(
        hours=12,
        limit=20,
        min_frequency=3,
    )

    sql, params = connection.execute.call_args.args

    cutoff, now, min_frequency, limit = params

    assert (now - cutoff).total_seconds() == 12 * 3600
    assert min_frequency == 3
    assert limit == 20


def test_query_grouping(repository):
    repo, connection = repository

    repo.get_hot_queries()

    sql = connection.execute.call_args.args[0]
    sql = " ".join(sql.upper().split())

    assert "GROUP BY QUERY_KEY, STRATEGY" in sql
    assert "HAVING COUNT(*)" in sql


@pytest.mark.parametrize(
    "kwargs",
    [
        {"hours": 0},
        {"hours": -1},
        {"limit": 0},
        {"limit": -1},
        {"min_frequency": 0},
        {"min_frequency": -1},
    ],
)
def test_invalid_parameters(repository, kwargs):
    repo, connection = repository

    with pytest.raises(ValueError):
        repo.get_hot_queries(**kwargs)

    connection.execute.assert_not_called()


def test_database_failure(repository):
    repo, connection = repository

    connection.execute.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(RuntimeError):
        repo.get_hot_queries()