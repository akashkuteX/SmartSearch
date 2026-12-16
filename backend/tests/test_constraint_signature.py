from decimal import Decimal

import pytest

from backend.app.cache.constraint_signature import ConstraintSignature
from backend.app.cache.key_builder import CacheKeyBuilder
from backend.app.models.search import SearchRequest, SearchFilters


@pytest.fixture
def validator():
    return ConstraintSignature(version="v1")


# Verify safe conversational variations
@pytest.mark.parametrize(
    "query",
    [
        "find me wireless headphones",
        "show me wireless headphones",
        "please find me wireless headphones",
        "please show me wireless headphones",
        "search for wireless headphones",
        "look for wireless headphones",
        "  WIRELESS   HEADPHONES  ",
    ],
)
def test_safe_variations(validator, query):
    first = SearchRequest(query=query)
    second = SearchRequest(query="wireless headphones")

    assert validator.compatible(first, second)


# Reject incompatible query constraints
@pytest.mark.parametrize(
    "first,second",
    [
        ("wired headphones", "wireless headphones"),
        ("wireless headphones", "bluetooth headphones"),
        ("headphones under 2000", "headphones under 5000"),
        ("headphones under 2000", "headphones over 2000"),
        ("headphones with microphone", "headphones without microphone"),
        ("sony headphones", "jbl headphones"),
        ("headphones under 2000 rupees", "headphones under 2000 dollars"),
        ("wireless headphones", "preferably wireless headphones"),
        ("black headphones", "white headphones"),
        ("phone charger", "laptop charger"),
        ("headphones", "headphones not wireless"),
        ("usb c to hdmi", "hdmi to usb c"),
    ],
)
def test_incompatible_queries(validator, first, second):
    assert not validator.compatible(
        SearchRequest(query=first),
        SearchRequest(query=second),
    )


# Preserve explicit API filters
@pytest.mark.parametrize(
    "first_filters,second_filters",
    [
        (
            {"max_price": Decimal("2000")},
            {"max_price": Decimal("5000")},
        ),
        (
            {"min_price": Decimal("1000")},
            {"min_price": Decimal("2000")},
        ),
        (
            {"brand": "Sony"},
            {"brand": "JBL"},
        ),
        (
            {"currency": "INR"},
            {"currency": "USD"},
        ),
        (
            {"in_stock": True},
            {"in_stock": False},
        ),
        (
            {"min_rating": 3.0},
            {"min_rating": 4.0},
        ),
    ],
)
def test_different_filters(
    validator,
    first_filters,
    second_filters,
):
    first = SearchRequest(
        query="find me headphones",
        filters=SearchFilters(**first_filters),
    )

    second = SearchRequest(
        query="show me headphones",
        filters=SearchFilters(**second_filters),
    )

    assert not validator.compatible(first, second)


# Accept equivalent explicit filters
def test_equivalent_filters(validator):
    first = SearchRequest(
        query="find me headphones",
        filters=SearchFilters(max_price=Decimal("2000.00")),
    )

    second = SearchRequest(
        query="show me headphones",
        filters=SearchFilters(max_price=Decimal("2000")),
    )

    assert validator.compatible(first, second)


# Separate retrieval strategies
def test_strategy_isolation(validator):
    request = SearchRequest(query="wireless headphones")

    signatures = {
        validator.build(request, strategy="keyword"),
        validator.build(request, strategy="semantic"),
        validator.build(request, strategy="hybrid"),
    }

    assert len(signatures) == 3


# Separate cache versions
def test_version_isolation():
    request = SearchRequest(query="wireless headphones")

    first = ConstraintSignature(version="v1")
    second = ConstraintSignature(version="v2")

    assert first.build(request) != second.build(request)


# Preserve pagination independence
def test_pagination_independence(validator):
    first = SearchRequest(
        query="find me headphones",
        page=1,
        page_size=10,
    )

    second = SearchRequest(
        query="show me headphones",
        page=2,
        page_size=20,
    )

    assert validator.compatible(first, second)


# Distinguish exact keys from compatibility signatures
def test_exact_key_difference(validator):
    first = SearchRequest(query="find me headphones")
    second = SearchRequest(query="show me headphones")

    builder = CacheKeyBuilder(version="v1")

    assert builder.build(first) != builder.build(second)
    assert validator.build(first) == validator.build(second)


# Preserve original request
def test_request_mutation(validator):
    request = SearchRequest(query="find me headphones")

    validator.build(request)

    assert request.query == "find me headphones"


# Preserve unrecognized prefixes
def test_unknown_prefix():
    query = "do not show me wireless headphones"

    assert ConstraintSignature.canonicalize(query) == query


# Remove only one recognized prefix
def test_single_prefix_removal():
    query = "find me show me headphones"

    assert (
        ConstraintSignature.canonicalize(query)
        == "show me headphones"
    )


# Preserve incomplete request phrases
def test_incomplete_prefix():
    assert ConstraintSignature.canonicalize("find me") == "find me"


# Reject empty queries
@pytest.mark.parametrize("query", ["", "   "])
def test_empty_query(validator, query):
    with pytest.raises(ValueError):
        validator.build(SearchRequest(query=query))