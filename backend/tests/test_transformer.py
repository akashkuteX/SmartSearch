from decimal import Decimal

from backend.app.ingestion.transformer import (
    parse_price,
    parse_rating,
    parse_count,
    category_slug,
    synthetic_stock,
)


def test_parse_price():
    assert parse_price("₹1,299.99") == Decimal("1299.99")


def test_parse_rating():
    assert parse_rating("4.5") == Decimal("4.5")


def test_invalid_rating():
    assert parse_rating("|") is None
    assert parse_rating("7") is None


def test_parse_count():
    assert parse_count("12,345") == 12345
    assert parse_count("") is None


def test_category_slug():
    category = "Electronics|Mobile Phones"

    assert category_slug(category) == category_slug(category)
    assert category_slug(category).startswith(
        "electronics-mobile-phones-"
    )


def test_synthetic_stock():
    first = synthetic_stock("SKU-001")
    second = synthetic_stock("SKU-001")

    assert first == second
    assert 0 <= first <= 100