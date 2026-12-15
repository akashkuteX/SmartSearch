from decimal import Decimal

import pytest

from backend.app.models.query_understanding import (
    ExtractedFilters,
)
from backend.app.models.search import SearchFilters
from backend.app.search.filter_conflict_detector import (
    FilterConflictDetector,
)


@pytest.fixture
def detector():
    return FilterConflictDetector()


def test_no_conflicts(detector):
    assert detector.detect(
        SearchFilters(),
        ExtractedFilters(),
    ) == []


def test_compatible_maximum_prices(detector):
    assert detector.detect(
        SearchFilters(max_price=Decimal("1000")),
        ExtractedFilters(
            max_price=Decimal("2000"),
            currency="INR",
        ),
    ) == []


def test_compatible_price_range(detector):
    assert detector.detect(
        SearchFilters(min_price=Decimal("500")),
        ExtractedFilters(
            max_price=Decimal("2000"),
            currency="INR",
        ),
    ) == []


def test_conflicting_minimum_price(detector):
    assert detector.detect(
        SearchFilters(min_price=Decimal("3000")),
        ExtractedFilters(
            max_price=Decimal("2000"),
            currency="INR",
        ),
    ) == ["price_range"]


def test_conflicting_maximum_price(detector):
    assert detector.detect(
        SearchFilters(max_price=Decimal("1000")),
        ExtractedFilters(
            min_price=Decimal("2000"),
            currency="INR",
        ),
    ) == ["price_range"]


def test_equal_price_boundary(detector):
    assert detector.detect(
        SearchFilters(min_price=Decimal("2000")),
        ExtractedFilters(
            max_price=Decimal("2000"),
            currency="INR",
        ),
    ) == []


def test_currency_conflict(detector):
    assert detector.detect(
        SearchFilters(currency="INR"),
        ExtractedFilters(currency="USD"),
    ) == ["currency"]


def test_skip_cross_currency_price_comparison(detector):
    assert detector.detect(
        SearchFilters(
            min_price=Decimal("3000"),
            currency="INR",
        ),
        ExtractedFilters(
            max_price=Decimal("100"),
            currency="USD",
        ),
    ) == ["currency"]


def test_skip_unspecified_currency(detector):
    assert detector.detect(
        SearchFilters(min_price=Decimal("3000")),
        ExtractedFilters(max_price=Decimal("2000")),
    ) == []


def test_matching_brands(detector):
    assert detector.detect(
        SearchFilters(brand="Sony"),
        ExtractedFilters(brand="sony"),
    ) == []


def test_conflicting_brands(detector):
    assert detector.detect(
        SearchFilters(brand="Sony"),
        ExtractedFilters(brand="Samsung"),
    ) == ["brand"]


def test_compatible_ratings(detector):
    assert detector.detect(
        SearchFilters(min_rating=4.5),
        ExtractedFilters(min_rating=4.0),
    ) == []


def test_multiple_conflicts(detector):
    assert detector.detect(
        SearchFilters(
            min_price=Decimal("3000"),
            brand="Sony",
        ),
        ExtractedFilters(
            max_price=Decimal("2000"),
            currency="INR",
            brand="Samsung",
        ),
    ) == ["price_range", "brand"]


def test_inputs_are_not_modified(detector):
    explicit = SearchFilters(
        max_price=Decimal("1000")
    )

    extracted = ExtractedFilters(
        max_price=Decimal("2000"),
        currency="INR",
    )

    before_explicit = explicit.model_dump()
    before_extracted = extracted.model_dump()

    detector.detect(explicit, extracted)

    assert explicit.model_dump() == before_explicit
    assert extracted.model_dump() == before_extracted