from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from backend.app.storage import database
from backend.app.storage.popularity_repository import (
    PopularityRepository,
)
from backend.app.models.recommendation import (
    RecommendationHit,
)


def make_row(product_id=1, score=5.0):

    return {
        "product_id": UUID(int=product_id),
        "sku": f"SKU-{product_id}",
        "title": f"Product {product_id}",
        "description": "Test product",
        "brand": "Test Brand",
        "price": Decimal("399.00"),
        "currency": "INR",
        "stock": 10,
        "rating": 4.5,
        "image_url": None,
        "recommendation_score": score,
    }


@pytest.fixture
def connection(monkeypatch):

    pool = MagicMock()
    conn = MagicMock()

    pool.connection.return_value.__enter__.return_value = conn

    monkeypatch.setattr(database, "pool", pool)

    conn.execute.return_value.fetchall.return_value = [
        make_row()
    ]

    return conn


@pytest.fixture
def repository():

    return PopularityRepository()


def test_trending_returns_recommendation_hits(
    repository, connection
):

    results = repository.get_trending()

    assert len(results) == 1
    assert isinstance(results[0], RecommendationHit)
    assert results[0].recommendation_score == 5.0


def test_trending_reason(repository, connection):

    results = repository.get_trending()

    assert results[0].reason == (
        "Trending based on recent interactions"
    )


def test_trending_empty(repository, connection):

    connection.execute.return_value.fetchall.return_value = []

    assert repository.get_trending() == []


def test_trending_parameters(repository, connection):

    repository.get_trending(
        limit=10,
        days=7,
        half_life_days=2.0,
        currency="USD",
    )

    params = connection.execute.call_args.args[1]

    now, half_life, cutoff, upper_bound, currency, limit = params

    assert isinstance(now, datetime)
    assert half_life == 2.0
    assert now - cutoff == timedelta(days=7)
    assert upper_bound == now
    assert currency == "USD"
    assert limit == 10


def test_trending_excludes_future_events(
    repository, connection
):

    repository.get_trending()

    query = connection.execute.call_args.args[0]

    assert "ui.occurred_at <= %s" in query


def test_trending_filters_stock(repository, connection):

    repository.get_trending()

    query = connection.execute.call_args.args[0]

    assert "p.stock > 0" in query


def test_trending_filters_currency(repository, connection):

    repository.get_trending()

    query = connection.execute.call_args.args[0]

    assert "p.currency = %s" in query


def test_trending_deterministic_order(
    repository, connection
):

    repository.get_trending()

    query = connection.execute.call_args.args[0]

    assert "pop.popularity_score DESC" in query
    assert "p.product_id" in query


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_trending_limit(repository, limit):

    with pytest.raises(ValueError):
        repository.get_trending(limit=limit)


@pytest.mark.parametrize("days", [0, -1])
def test_invalid_lookback(repository, days):

    with pytest.raises(ValueError):
        repository.get_trending(days=days)


@pytest.mark.parametrize(
    "half_life",
    [0, -1, float("inf"), float("-inf"), float("nan")],
)
def test_invalid_half_life(repository, half_life):

    with pytest.raises(ValueError):
        repository.get_trending(
            half_life_days=half_life
        )


def test_popular_returns_recommendation_hits(
    repository, connection
):

    results = repository.get_popular()

    assert len(results) == 1
    assert isinstance(results[0], RecommendationHit)
    assert results[0].reason == "Highly rated product"


def test_popular_empty(repository, connection):

    connection.execute.return_value.fetchall.return_value = []

    assert repository.get_popular() == []


def test_popular_parameters(repository, connection):

    repository.get_popular(
        limit=15,
        currency="USD",
    )

    params = connection.execute.call_args.args[1]

    assert params == ("USD", 15)


def test_popular_filters_stock(repository, connection):

    repository.get_popular()

    query = connection.execute.call_args.args[0]

    assert "stock > 0" in query


def test_popular_rating_order(repository, connection):

    repository.get_popular()

    query = connection.execute.call_args.args[0]

    assert "rating DESC NULLS LAST" in query
    assert "review_count DESC" in query


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_popular_limit(repository, limit):

    with pytest.raises(ValueError):
        repository.get_popular(limit=limit)


def test_database_failure_propagates(
    repository, connection
):

    connection.execute.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(RuntimeError):
        repository.get_trending()