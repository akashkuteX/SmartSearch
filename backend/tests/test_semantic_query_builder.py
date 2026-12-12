import pytest

from backend.app.models.search import (
    SearchRequest,
    SearchFilters,
)
from backend.app.search.semantic_query_builder import (
    SemanticQueryBuilder,
)


VECTOR = [1.0] + [0.0] * 383


def test_knn_query():
    request = SearchRequest(
        query="wireless headphones"
    )

    body = SemanticQueryBuilder.build(
        request,
        VECTOR,
    )

    knn = body["query"]["knn"]["embedding"]

    assert knn["vector"] == VECTOR
    assert knn["k"] == 100
    assert body["size"] == 100


def test_price_filter():
    request = SearchRequest(
        query="headphones",
        filters=SearchFilters(max_price=1000),
    )

    body = SemanticQueryBuilder.build(
        request,
        VECTOR,
    )

    filters = body["query"]["knn"]["embedding"][
        "filter"
    ]["bool"]["filter"]

    assert {
        "range": {
            "price": {"lte": 1000.0}
        }
    } in filters


def test_embedding_exists_filter():
    body = SemanticQueryBuilder.build(
        SearchRequest(query="headphones"),
        VECTOR,
    )

    filters = body["query"]["knn"]["embedding"][
        "filter"
    ]["bool"]["filter"]

    assert {
        "exists": {"field": "embedding"}
    } in filters


def test_embedding_excluded_from_response():
    body = SemanticQueryBuilder.build(
        SearchRequest(query="headphones"),
        VECTOR,
    )

    assert "embedding" in body["_source"]["excludes"]


def test_invalid_dimension():
    with pytest.raises(ValueError):
        SemanticQueryBuilder.build(
            SearchRequest(query="headphones"),
            [1.0, 0.0],
        )