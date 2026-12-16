from decimal import Decimal
from uuid import uuid4

import pytest

from backend.app.cache.key_builder import CacheKeyBuilder
from backend.app.models.search import SearchFilters, SearchRequest


@pytest.fixture
def builder():
    return CacheKeyBuilder(version="v1")


def make_request(query="wireless headphones", **filters):
    return SearchRequest(
        query=query,
        filters=SearchFilters(**filters),
    )


# Test deterministic key generation
def test_deterministic_key(builder):
    request = make_request()

    assert builder.build(request) == builder.build(request)


# Test consistency across instances
def test_cross_instance_consistency(builder):
    request = make_request()

    assert builder.build(request) == CacheKeyBuilder("v1").build(request)


# Test query normalization
@pytest.mark.parametrize(
    "query",
    [
        "WIRELESS HEADPHONES",
        "Wireless Headphones",
        "  wireless headphones  ",
        "wireless   headphones",
        "wireless\theadphones",
    ],
)
def test_equivalent_queries(builder, query):
    assert builder.build(make_request(query)) == builder.build(
        make_request()
    )


# Test Unicode case folding
def test_unicode_normalization(builder):
    assert builder.normalize_query("Straße") == "strasse"


# Preserve punctuation
def test_punctuation_preserved(builder):
    assert builder.normalize_query("USB-C cable") == "usb-c cable"


# Preserve meaningful query differences
@pytest.mark.parametrize(
    "query",
    [
        "wired headphones",
        "wireless headphones under 2000",
        "headphones preferably wireless",
        "headphones without wireless",
    ],
)
def test_different_queries(builder, query):
    assert builder.build(make_request(query)) != builder.build(
        make_request()
    )


# Normalize equivalent decimal values
def test_equivalent_prices(builder):
    first = make_request(max_price=Decimal("2000"))
    second = make_request(max_price=Decimal("2000.00"))

    assert builder.build(first) == builder.build(second)


# Normalize zero prices
def test_zero_price(builder):
    first = make_request(min_price=Decimal("0"))
    second = make_request(min_price=Decimal("0.00"))

    assert builder.build(first) == builder.build(second)


# Different filters must produce different keys
@pytest.mark.parametrize(
    "filters",
    [
        {"min_price": Decimal("1000")},
        {"max_price": Decimal("2000")},
        {"brand": "Sony"},
        {"category_id": uuid4()},
        {"currency": "USD"},
        {"in_stock": True},
        {"min_rating": 4.0},
    ],
)
def test_different_filters(builder, filters):
    assert builder.build(make_request(**filters)) != builder.build(
        make_request()
    )


# Test different retrieval strategies
def test_different_strategies(builder):
    request = make_request()

    keys = {
        builder.build(request, strategy="keyword"),
        builder.build(request, strategy="semantic"),
        builder.build(request, strategy="hybrid"),
    }

    assert len(keys) == 3


# Test cache version isolation
def test_different_versions(builder):
    request = make_request()

    assert builder.build(request) != CacheKeyBuilder("v2").build(request)


# Pagination must not affect cache keys
def test_pagination_independence(builder):
    first = SearchRequest(
        query="wireless headphones",
        page=1,
        page_size=10,
    )

    second = SearchRequest(
        query="wireless headphones",
        page=2,
        page_size=20,
    )

    assert builder.build(first) == builder.build(second)


# Sorting must not affect execution plan keys
def test_sort_independence(builder):
    first = SearchRequest(
        query="wireless headphones",
        sort_by="relevance",
    )

    second = SearchRequest(
        query="wireless headphones",
        sort_by="price_asc",
    )

    assert builder.build(first) == builder.build(second)


# Reject empty queries
@pytest.mark.parametrize("query", ["", " ", "\t\n"])
def test_empty_query(builder, query):
    with pytest.raises(ValueError):
        builder.build(make_request(query))


# Reject empty cache versions
@pytest.mark.parametrize("version", ["", "   "])
def test_invalid_version(version):
    with pytest.raises(ValueError):
        CacheKeyBuilder(version)


# Verify key namespace and digest format
def test_key_format(builder):
    key = builder.build(make_request())
    prefix = "smartsearch:enrichment:v1:"

    assert key.startswith(prefix)

    digest = key.removeprefix(prefix)

    assert len(digest) == 64
    assert all(char in "0123456789abcdef" for char in digest)


# Ensure request data remains unchanged
def test_request_not_modified(builder):
    request = make_request(
        "Wireless Headphones",
        max_price=Decimal("2000.00"),
    )

    original = request.model_copy(deep=True)

    builder.build(request)

    assert request == original