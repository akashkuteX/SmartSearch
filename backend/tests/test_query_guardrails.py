
from decimal import Decimal

import pytest

from backend.app.models.query_understanding import (
    QueryUnderstanding,
    QueryAttribute,
    QueryIntent,
    ExtractedFilters,
)
from backend.app.search.query_guardrails import (
    QueryGuardrails,
)


@pytest.fixture
def guardrails():
    return QueryGuardrails()


# Build reusable interpretations
def make_interpretation(
    query,
    product_type=None,
    attributes=None,
    filters=None,
    intent="product_search",
):
    return QueryUnderstanding(
        original_query=query,
        rewritten_query=query,
        intent=intent,
        product_type=product_type,
        attributes=attributes or [],
        filters=filters or ExtractedFilters(),
    )


# Build reusable attributes
def make_attribute(
    name,
    value,
    constraint="hard",
):
    return QueryAttribute(
        name=name,
        value=value,
        constraint=constraint,
    )


# Preserve original query
def test_original_query(guardrails):
    result = guardrails.validate(
        "wireless headphones",
        make_interpretation("gaming mouse"),
    )

    assert result.original_query == "wireless headphones"


# Preserve retrieval information
def test_rewritten_query(guardrails):
    interpretation = make_interpretation(
        "wireless headphones"
    )

    interpretation.rewritten_query = "headphones"

    result = guardrails.validate(
        "wireless headphones",
        interpretation,
    )

    assert result.rewritten_query == "wireless headphones"


# Remove hallucinated attributes
def test_hallucinated_attribute(guardrails):
    query = "power bank"

    interpretation = make_interpretation(
        query,
        attributes=[
            make_attribute("connectivity", "usb")
        ],
    )

    result = guardrails.validate(query, interpretation)

    assert result.attributes == []


# Preserve grounded attributes
def test_grounded_attribute(guardrails):
    query = "wireless headphones"

    interpretation = make_interpretation(
        query,
        attributes=[
            make_attribute("connectivity", "wireless")
        ],
    )

    result = guardrails.validate(query, interpretation)

    assert len(result.attributes) == 1
    assert result.attributes[0].value == "wireless"


# Reject unsupported placeholder values
def test_placeholder_attribute(guardrails):
    query = "Samsung monitor"

    interpretation = make_interpretation(
        query,
        attributes=[
            make_attribute("connectivity", "none")
        ],
    )

    result = guardrails.validate(query, interpretation)

    assert result.attributes == []


# Ground boolean-like features
def test_feature_attribute(guardrails):
    query = "headphones with noise cancellation"

    interpretation = make_interpretation(
        query,
        attributes=[
            make_attribute("noise_cancellation", "yes")
        ],
    )

    result = guardrails.validate(query, interpretation)

    assert len(result.attributes) == 1


# Correct soft preferences
def test_soft_preference(guardrails):
    query = "keyboard preferably wireless"

    interpretation = make_interpretation(
        query,
        attributes=[
            make_attribute("connectivity", "wireless")
        ],
    )

    result = guardrails.validate(query, interpretation)

    assert result.attributes[0].constraint == "soft"


# Remove duplicate attributes
def test_duplicate_attributes(guardrails):
    query = "wireless headphones"

    attribute = make_attribute(
        "connectivity", "wireless"
    )

    interpretation = make_interpretation(
        query,
        attributes=[attribute, attribute],
    )

    result = guardrails.validate(query, interpretation)

    assert len(result.attributes) == 1


# Remove duplicated filter attributes
def test_filter_attribute(guardrails):
    query = "gaming mouse with rating above 4"

    interpretation = make_interpretation(
        query,
        attributes=[
            make_attribute("rating", "above 4")
        ],
    )

    result = guardrails.validate(query, interpretation)

    assert result.attributes == []
    assert result.filters.min_rating == 4.0


# Correct hallucinated price and rating
def test_filter_replacement(guardrails):
    query = "headphones under 2000 rupees"

    interpretation = make_interpretation(
        query,
        filters=ExtractedFilters(
            max_price=5000,
            min_rating=4.5,
            currency="USD",
        ),
    )

    result = guardrails.validate(query, interpretation)

    assert result.filters.max_price == Decimal("2000")
    assert result.filters.min_rating is None
    assert result.filters.currency == "INR"


# Preserve explicit brand
def test_explicit_brand(guardrails):
    query = "Sony bluetooth speaker"

    interpretation = make_interpretation(
        query,
        filters=ExtractedFilters(brand="Sony"),
    )

    result = guardrails.validate(query, interpretation)

    assert result.filters.brand == "Sony"


# Reject hallucinated brand
def test_hallucinated_brand(guardrails):
    query = "bluetooth speaker"

    interpretation = make_interpretation(
        query,
        filters=ExtractedFilters(brand="Sony"),
    )

    result = guardrails.validate(query, interpretation)

    assert result.filters.brand is None


# Preserve supported category
def test_valid_category(guardrails):
    query = "wireless headphones"

    interpretation = make_interpretation(
        query,
        filters=ExtractedFilters(category="headphones"),
    )

    result = guardrails.validate(
        query,
        interpretation,
        categories=["Headphones", "Speakers"],
    )

    assert result.filters.category == "Headphones"


# Reject unsupported category
def test_invalid_category(guardrails):
    query = "wireless headphones"

    interpretation = make_interpretation(
        query,
        filters=ExtractedFilters(category="Furniture"),
    )

    result = guardrails.validate(
        query,
        interpretation,
        categories=["Headphones", "Speakers"],
    )

    assert result.filters.category is None


# Reject category without taxonomy context
def test_missing_taxonomy(guardrails):
    query = "wireless headphones"

    interpretation = make_interpretation(
        query,
        filters=ExtractedFilters(category="Headphones"),
    )

    result = guardrails.validate(query, interpretation)

    assert result.filters.category is None


# Reject invented product type
def test_hallucinated_product(guardrails):
    query = "wireless headphones"

    interpretation = make_interpretation(
        query,
        product_type="speaker",
    )

    result = guardrails.validate(query, interpretation)

    assert result.product_type is None


# Preserve grounded product type
def test_grounded_product(guardrails):
    query = "wireless headphones"

    interpretation = make_interpretation(
        query,
        product_type="headphones",
    )

    result = guardrails.validate(query, interpretation)

    assert result.product_type == "headphones"


# Correct use-case intent
def test_use_case_intent(guardrails):
    query = "something to connect my laptop to a monitor"

    interpretation = make_interpretation(
        query,
        product_type="monitor",
        attributes=[
            make_attribute("connectivity", "laptop")
        ],
    )

    result = guardrails.validate(query, interpretation)

    assert result.intent == QueryIntent.USE_CASE_SEARCH
    assert result.product_type is None
    assert result.attributes == []


# Correct unrelated query intent
def test_unknown_intent(guardrails):
    query = "what is the capital of France"

    interpretation = make_interpretation(
        query,
        intent="use_case_search",
    )

    result = guardrails.validate(query, interpretation)

    assert result.intent == QueryIntent.UNKNOWN
    assert result.product_type is None


# Match complete words
def test_complete_word_matching(guardrails):
    assert not guardrails.contains_phrase(
        "wireless headphones", "wire"
    )


# Avoid modifying original interpretation
def test_original_unchanged(guardrails):
    query = "power bank"

    interpretation = make_interpretation(
        query,
        attributes=[
            make_attribute("connectivity", "usb")
        ],
    )

    guardrails.validate(query, interpretation)

    assert len(interpretation.attributes) == 1

# Normalize different attribute separators
def test_normalize_separators(guardrails):
    expected = "noise cancellation"

    assert guardrails.normalize("noise_cancellation") == expected
    assert guardrails.normalize("noise-cancellation") == expected
    assert guardrails.normalize("NOISE CANCELLATION") == expected