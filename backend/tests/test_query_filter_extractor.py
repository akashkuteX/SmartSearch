
from decimal import Decimal

import pytest

from backend.app.search.query_filter_extractor import (
    QueryFilterExtractor,
)


@pytest.fixture
def extractor():
    return QueryFilterExtractor()


# Extract maximum price
def test_max_price(extractor):
    result = extractor.extract(
        "headphones under 2000 rupees"
    )

    assert result.max_price == Decimal("2000")
    assert result.min_price is None
    assert result.currency == "INR"


# Extract minimum price
def test_min_price(extractor):
    result = extractor.extract(
        "keyboard above 500 INR"
    )

    assert result.min_price == Decimal("500")


# Extract price range
def test_price_range(extractor):
    result = extractor.extract(
        "monitor between 5000 and 10000 rupees"
    )

    assert result.min_price == Decimal("5000")
    assert result.max_price == Decimal("10000")


# Handle currency symbols
def test_currency_symbol(extractor):
    result = extractor.extract(
        "headphones under ₹2000"
    )

    assert result.max_price == Decimal("2000")
    assert result.currency == "INR"


# Handle USD
def test_usd(extractor):
    result = extractor.extract(
        "keyboard under 100 USD"
    )

    assert result.max_price == Decimal("100")
    assert result.currency == "USD"


# Handle thousands separators
def test_thousands_separator(extractor):
    result = extractor.extract(
        "monitor under 10,000 rupees"
    )

    assert result.max_price == Decimal("10000")


# Preserve decimal precision
def test_decimal_price(extractor):
    result = extractor.extract(
        "cable under 499.99 INR"
    )

    assert result.max_price == Decimal("499.99")


# Handle suffix price expressions
def test_price_suffix(extractor):
    result = extractor.extract(
        "headphones ₹2000 or less"
    )

    assert result.max_price == Decimal("2000")


# Extract rating
def test_rating(extractor):
    result = extractor.extract(
        "gaming mouse with rating above 4"
    )

    assert result.min_rating == 4.0
    assert result.min_price is None


# Extract price and rating independently
def test_price_and_rating(extractor):
    result = extractor.extract(
        "headphones under 2000 rupees "
        "with rating above 4"
    )

    assert result.max_price == Decimal("2000")
    assert result.min_rating == 4.0
    assert result.min_price is None


# Reject invalid rating
def test_invalid_rating(extractor):
    result = extractor.extract(
        "mouse with rating above 7"
    )

    assert result.min_rating is None


# Avoid inventing filters
def test_no_filters(extractor):
    result = extractor.extract("power bank")

    assert all(
        value is None
        for value in result.model_dump().values()
    )


# Avoid assuming currency
def test_missing_currency(extractor):
    result = extractor.extract(
        "headphones under 2000"
    )

    assert result.max_price is None
    assert result.currency is None


# Avoid enforcing soft price preferences
def test_soft_price(extractor):
    result = extractor.extract(
        "headphones preferably under 2000 rupees"
    )

    assert result.max_price is None


# Reject contradictory price ranges
def test_invalid_price_range(extractor):
    result = extractor.extract(
        "monitor between 10000 and 5000 rupees"
    )

    assert result.min_price is None
    assert result.max_price is None


# Avoid confusing product numbers with prices
def test_product_number(extractor):
    result = extractor.extract("iPhone 15")

    assert result.min_price is None
    assert result.max_price is None


# Handle uppercase input
def test_case_insensitivity(extractor):
    result = extractor.extract(
        "HEADPHONES UNDER 2000 INR"
    )

    assert result.max_price == Decimal("2000")
    assert result.currency == "INR"


# Avoid ambiguous mixed currencies
def test_mixed_currency(extractor):
    result = extractor.extract(
        "headphones under 2000 INR or 25 USD"
    )

    assert result.currency is None
    assert result.max_price is None
