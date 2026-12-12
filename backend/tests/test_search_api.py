from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from opensearchpy.exceptions import (
    ConnectionError as SearchConnectionError,
    ConnectionTimeout,
)

from backend.app.main import app
from backend.app.api.dependencies import get_keyword_service
from backend.app.models.search import SearchResponse
from backend.app.api.dependencies import (
    get_semantic_service,
)


@pytest.fixture
def api():
    service = Mock()

    service.search.return_value = SearchResponse(
        query="headphones",
        results=[],
        total=0,
        page=1,
        page_size=20,
        total_pages=0,
        took_ms=2,
    )

    app.dependency_overrides[get_keyword_service] = (
        lambda: service
    )
    app.dependency_overrides[get_semantic_service] = (
    lambda: Mock()
)
    client = TestClient(app)

    try:
        yield client, service
    finally:
        client.close()
        app.dependency_overrides.pop(
            get_keyword_service, None
        )


def test_search_endpoint(api):
    client, service = api

    response = client.get(
        "/v1/search?q=headphones"
    )

    assert response.status_code == 200
    assert response.json()["query"] == "headphones"

    service.search.assert_called_once()


def test_search_parameters(api):
    client, service = api

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones",
            "max_price": 2000,
            "in_stock": True,
            "page": 2,
            "page_size": 10,
            "sort_by": "price_asc",
        },
    )

    assert response.status_code == 200

    request = service.search.call_args.args[0]

    assert request.query == "headphones"
    assert request.filters.max_price == 2000
    assert request.filters.in_stock is True
    assert request.page == 2
    assert request.page_size == 10
    assert request.sort_by == "price_asc"


def test_empty_results(api):
    client, _ = api

    response = client.get("/v1/search")

    assert response.status_code == 200
    assert response.json()["results"] == []
    assert response.json()["total"] == 0


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 101},
        {"min_price": -10},
        {"min_rating": 6},
        {"sort_by": "invalid"},
        {"min_price": 2000, "max_price": 1000},
        {"page": 501, "page_size": 20},
    ],
)
def test_invalid_parameters(api, params):
    client, service = api

    response = client.get(
        "/v1/search",
        params=params,
    )

    assert response.status_code == 422

    service.search.assert_not_called()


def test_search_unavailable(api):
    client, service = api

    service.search.side_effect = SearchConnectionError(
        "N/A",
        "Connection refused",
    )

    response = client.get("/v1/search")

    assert response.status_code == 503


def test_search_timeout(api):
    client, service = api

    service.search.side_effect = ConnectionTimeout(
        "TIMEOUT",
        "Request timed out",
    )

    response = client.get("/v1/search")

    assert response.status_code == 504