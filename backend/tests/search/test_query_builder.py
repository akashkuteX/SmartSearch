import pytest
from pydantic import ValidationError

from backend.app.models.search import (
    SearchRequest,
    SearchFilters,
)
from backend.app.search.query_builder import QueryBuilder


def test_keyword_query():
    request = SearchRequest(
        query="wireless headphones"
    )

    result = QueryBuilder.build(request)

    match = result["query"]["bool"]["must"][0]["multi_match"]

    assert match["query"] == "wireless headphones"
    assert match["fields"] == ["title^3", "description"]


def test_empty_query():
    result = QueryBuilder.build(SearchRequest())

    assert result["query"]["bool"]["must"] == [
        {"match_all": {}}
    ]


def test_price_filter():
    request = SearchRequest(
        filters=SearchFilters(
            min_price=500,
            max_price=2000,
        )
    )

    filters = QueryBuilder.build_filters(request)

    assert {
        "range": {
            "price": {"gte": 500, "lte": 2000}
        }
    } in filters


def test_stock_filter():
    request = SearchRequest(
        filters=SearchFilters(in_stock=True)
    )

    filters = QueryBuilder.build_filters(request)

    assert {
        "range": {"stock": {"gt": 0}}
    } in filters


def test_brand_filter():
    request = SearchRequest(
        filters=SearchFilters(brand="Sony")
    )

    assert {
        "term": {"brand": "Sony"}
    } in QueryBuilder.build_filters(request)


def test_pagination():
    request = SearchRequest(
        page=3,
        page_size=20,
    )

    result = QueryBuilder.build(request)

    assert result["from"] == 40
    assert result["size"] == 20


def test_price_sorting():
    request = SearchRequest(sort_by="price_asc")

    result = QueryBuilder.build(request)

    assert result["sort"][0] == {"price": "asc"}


def test_invalid_price_range():
    with pytest.raises(ValidationError):
        SearchFilters(
            min_price=2000,
            max_price=1000,
        )


def test_invalid_page_size():
    with pytest.raises(ValidationError):
        SearchRequest(page_size=101)


def test_result_window_limit():
    with pytest.raises(ValidationError):
        SearchRequest(page=501, page_size=20)