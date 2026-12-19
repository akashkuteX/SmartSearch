from unittest.mock import MagicMock
from uuid import UUID

import pytest

from backend.app.storage import database
from backend.app.storage.recommendation_repository import (
    RecommendationRepository,
)


def make_row():

    return {
        "product_id": UUID(int=1),
        "sku": "SKU-1",
        "title": "USB Cable",
        "description": "Charging cable",
        "brand": "Test Brand",
        "price": 399,
        "currency": "INR",
        "stock": 10,
        "rating": 4.5,
        "image_url": None,
        "recommendation_score": 0.9,
    }


@pytest.fixture
def connection(monkeypatch):

    pool = MagicMock()

    conn = pool.connection.return_value.__enter__.return_value

    conn.execute.return_value.fetchall.return_value = [
        make_row()
    ]

    monkeypatch.setattr(database, "pool", pool)

    return conn


@pytest.fixture
def repository():

    return RecommendationRepository()


def test_category_retrieval(repository, connection):

    results = repository.get_by_category("usbcables")

    assert len(results) == 1
    assert results[0].title == "USB Cable"
    assert results[0].recommendation_score == 0.9


def test_category_normalization(repository, connection):

    repository.get_by_category(
        "  USBCables  ",
        limit=10,
    )

    _, params = connection.execute.call_args.args

    assert params == ("usbcables", "INR", 10)


def test_category_query_filters(repository, connection):

    repository.get_by_category("usbcables")

    query, _ = connection.execute.call_args.args

    assert "LOWER(TRIM(c.name)) = %s" in query
    assert "p.stock > 0" in query
    assert "p.currency = %s" in query


def test_blank_category(repository, connection):

    assert repository.get_by_category("   ") == []

    connection.execute.assert_not_called()


def test_category_currency(repository, connection):

    repository.get_by_category(
        "usbcables",
        limit=5,
        currency="USD",
    )

    _, params = connection.execute.call_args.args

    assert params == ("usbcables", "USD", 5)


def test_discovery_retrieval(repository, connection):

    results = repository.get_discovery(
        ["usbcables"]
    )

    assert len(results) == 1
    assert results[0].reason == "Discover something new"


def test_discovery_normalization(repository, connection):

    repository.get_discovery(
        [" USBCables ", "usbcables", "HEADPHONES", ""],
        limit=10,
    )

    _, params = connection.execute.call_args.args

    assert params == (
        ["headphones", "usbcables"],
        "INR",
        10,
    )


def test_discovery_exclusion(repository, connection):

    repository.get_discovery(["usbcables"])

    query, _ = connection.execute.call_args.args

    assert "WHERE NOT" in query
    assert "ANY(%s::text[])" in query
    assert "p.stock > 0" in query


def test_discovery_empty_exclusions(
    repository, connection
):

    repository.get_discovery([])

    _, params = connection.execute.call_args.args

    assert params[0] == []


def test_deterministic_order(repository, connection):

    repository.get_by_category("usbcables")

    query, _ = connection.execute.call_args.args

    assert "p.rating DESC NULLS LAST" in query
    assert "p.review_count DESC" in query
    assert "p.product_id" in query


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_category_limit(repository, limit):

    with pytest.raises(ValueError):
        repository.get_by_category(
            "usbcables", limit=limit
        )


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_discovery_limit(repository, limit):

    with pytest.raises(ValueError):
        repository.get_discovery([], limit=limit)


def test_empty_results(repository, connection):

    connection.execute.return_value.fetchall.return_value = []

    assert repository.get_by_category("usbcables") == []
    assert repository.get_discovery([]) == []


def test_database_failure(repository, connection):

    connection.execute.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(RuntimeError):
        repository.get_by_category("usbcables")