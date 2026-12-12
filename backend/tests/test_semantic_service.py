from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.app.models.search import SearchRequest
from backend.app.search.semantic_service import (
    SemanticSearchService,
)


VECTOR = [1.0] + [0.0] * 383


def make_hit(title, price, score):

    return {
        "_score": score,
        "_source": {
            "product_id": str(uuid4()),
            "sku": str(uuid4()),
            "title": title,
            "description": "Test product",
            "brand": "Test Brand",
            "price": price,
            "currency": "INR",
            "stock": 10,
            "rating": 4.5,
        },
    }


def create_service():

    repository = Mock()
    embedder = Mock()

    embedder.embed_query.return_value = VECTOR

    repository.search.return_value = {
        "took": 5,
        "hits": {
            "hits": [
                make_hit("Power Bank", 1500, 0.9),
                make_hit("USB Charger", 500, 0.8),
                make_hit("Battery Pack", 2000, 0.7),
            ]
        },
    }

    return SemanticSearchService(
        repository,
        embedder,
    )


def test_semantic_search():
    service = create_service()

    response = service.search(
        SearchRequest(query="portable charger")
    )

    assert response.total == 3
    assert response.results[0].title == "Power Bank"

    service.embedder.embed_query.assert_called_once_with(
        "portable charger"
    )


def test_pagination():
    service = create_service()

    response = service.search(
        SearchRequest(
            query="charger",
            page=2,
            page_size=1,
        )
    )

    assert len(response.results) == 1
    assert response.results[0].title == "USB Charger"
    assert response.total_pages == 3


def test_price_sort():
    service = create_service()

    response = service.search(
        SearchRequest(
            query="charger",
            sort_by="price_asc",
        )
    )

    assert response.results[0].title == "USB Charger"


def test_empty_query():
    service = create_service()

    with pytest.raises(ValueError):
        service.search(
            SearchRequest(query=" ")
        )

    service.embedder.embed_query.assert_not_called()


def test_candidate_limit():
    service = create_service()

    with pytest.raises(ValueError):
        service.search(
            SearchRequest(
                query="charger",
                page=6,
                page_size=20,
            )
        )


def test_no_results():
    service = create_service()

    service.repository.search.return_value = {
        "hits": {"hits": []}
    }

    response = service.search(
        SearchRequest(query="charger")
    )

    assert response.total == 0
    assert response.results == []
    assert response.total_pages == 0