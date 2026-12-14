
from decimal import Decimal

import pytest
from pydantic import ValidationError

from backend.app.models.query_understanding import (
    QueryIntent,
    QueryAttribute,
    ExtractedFilters,
    QueryUnderstanding,
)


# Validate complete query interpretation
def test_valid_query_understanding():
    result = QueryUnderstanding(
        original_query="wireless headphones under 2000",
        rewritten_query="wireless headphones",
        intent="product_search",
        product_type="headphones",
        attributes=[
            QueryAttribute(
                name="connectivity",
                value="wireless",
                constraint="hard",
            )
        ],
        filters=ExtractedFilters(
            max_price=2000,
            currency="INR",
        ),
    )

    assert result.intent == QueryIntent.PRODUCT_SEARCH
    assert result.filters.max_price == Decimal("2000")
    assert result.attributes[0].constraint == "hard"


# Validate default values
def test_default_values():
    result = QueryUnderstanding(
        original_query="headphones",
        rewritten_query="headphones",
        intent="product_search",
    )

    assert result.attributes == []
    assert result.product_type is None
    assert result.filters.max_price is None
    assert result.filters.in_stock is None


# Reject unsupported intent
def test_invalid_intent():
    with pytest.raises(ValidationError):
        QueryUnderstanding(
            original_query="headphones",
            rewritten_query="headphones",
            intent="random_intent",
        )


# Reject invalid constraint type
def test_invalid_constraint():
    with pytest.raises(ValidationError):
        QueryAttribute(
            name="connectivity",
            value="wireless",
            constraint="optional",
        )


# Reject negative price
def test_negative_price():
    with pytest.raises(ValidationError):
        ExtractedFilters(max_price=-100)


# Reject invalid price range
def test_invalid_price_range():
    with pytest.raises(ValidationError):
        ExtractedFilters(
            min_price=3000,
            max_price=1000,
        )


# Accept equal price boundaries
def test_equal_price_boundaries():
    filters = ExtractedFilters(
        min_price=1000,
        max_price=1000,
    )

    assert filters.min_price == filters.max_price


# Reject invalid currency format
def test_invalid_currency():
    with pytest.raises(ValidationError):
        ExtractedFilters(currency="rupees")


# Reject invalid rating
def test_invalid_rating():
    with pytest.raises(ValidationError):
        ExtractedFilters(min_rating=6)


# Reject unsupported filter
def test_unknown_filter():
    with pytest.raises(ValidationError):
        ExtractedFilters(discount_percentage=50)


# Reject blank original query
def test_blank_original_query():
    with pytest.raises(ValidationError):
        QueryUnderstanding(
            original_query="   ",
            rewritten_query="headphones",
            intent="product_search",
        )


# Reject blank rewritten query
def test_blank_rewritten_query():
    with pytest.raises(ValidationError):
        QueryUnderstanding(
            original_query="headphones",
            rewritten_query="   ",
            intent="product_search",
        )


# Validate JSON deserialization
def test_json_deserialization():
    raw = """
    {
        "original_query": "headphones under 2000",
        "rewritten_query": "headphones",
        "intent": "product_search",
        "filters": {
            "max_price": 2000,
            "currency": "INR"
        }
    }
    """

    result = QueryUnderstanding.model_validate_json(raw)

    assert result.filters.max_price == Decimal("2000")
    assert result.filters.currency == "INR"


# Validate JSON round trip
def test_json_round_trip():
    original = QueryUnderstanding(
        original_query="wireless headphones",
        rewritten_query="wireless headphones",
        intent="product_search",
        filters=ExtractedFilters(max_price=2000),
    )

    restored = QueryUnderstanding.model_validate_json(
        original.model_dump_json()
    )

    assert restored == original


# Validate generated JSON schema
def test_json_schema():
    schema = QueryUnderstanding.model_json_schema()

    assert "original_query" in schema["properties"]
    assert "rewritten_query" in schema["properties"]
    assert "intent" in schema["properties"]
    assert "filters" in schema["properties"]
    assert schema["additionalProperties"] is False
