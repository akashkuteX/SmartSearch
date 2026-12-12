from unittest.mock import Mock
from uuid import uuid4

from backend.app.models.search import SearchRequest
from backend.app.search.keyword_service import (
    KeywordSearchService,
)


def test_keyword_search():
    repository = Mock()

    repository.search.return_value = {
        "took": 5,
        "hits": {
            "total": {"value": 21},
            "hits": [
                {
                    "_score": 8.5,
                    "_source": {
                        "product_id": str(uuid4()),
                        "sku": "TEST-001",
                        "title": "Wireless Headphones",
                        "description": "Bluetooth audio",
                        "brand": "Test Brand",
                        "price": 1499.99,
                        "currency": "INR",
                        "stock": 10,
                    },
                }
            ],
        },
    }

    service = KeywordSearchService(repository)

    result = service.search(
        SearchRequest(query="headphones")
    )

    assert result.total == 21
    assert result.total_pages == 2
    assert result.took_ms == 5
    assert result.results[0].score == 8.5
    assert result.results[0].title == "Wireless Headphones"

    repository.search.assert_called_once()


def test_no_search_results():
    repository = Mock()

    repository.search.return_value = {
        "took": 2,
        "hits": {
            "total": {"value": 0},
            "hits": [],
        },
    }

    service = KeywordSearchService(repository)

    result = service.search(
        SearchRequest(query="unknownproduct")
    )

    assert result.results == []
    assert result.total == 0
    assert result.total_pages == 0