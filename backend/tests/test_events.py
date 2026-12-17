from datetime import datetime, timezone
from uuid import UUID

import pytest
from pydantic import ValidationError

from backend.app.models.events import SearchEvent


@pytest.fixture
def event_data():
    return {
        "query": "wireless headphones",
        "strategy": "hybrid",
        "enriched": True,
        "result_count": 20,
        "cache_tier": "l1",
        "latency_ms": 162.25,
    }


def test_event_creation(event_data):
    event = SearchEvent(**event_data)

    assert isinstance(event.event_id, UUID)
    assert event.event_type == "search.completed"
    assert event.schema_version == 1
    assert event.occurred_at.tzinfo is not None
    assert event.query == "wireless headphones"


def test_unique_event_ids(event_data):
    first = SearchEvent(**event_data)
    second = SearchEvent(**event_data)

    assert first.event_id != second.event_id


def test_event_serialization(event_data):
    event = SearchEvent(**event_data)

    restored = SearchEvent.model_validate_json(
        event.model_dump_json()
    )

    assert restored == event


def test_default_filters(event_data):
    event = SearchEvent(**event_data)

    assert event.filters.currency == "INR"
    assert event.filters.in_stock is False


def test_explicit_filters(event_data):
    event_data["filters"] = {
        "max_price": 2000,
        "in_stock": True,
        "brand": "Sony",
    }

    event = SearchEvent(**event_data)

    assert event.filters.max_price == 2000
    assert event.filters.in_stock is True
    assert event.filters.brand == "Sony"


@pytest.mark.parametrize(
    "field,value",
    [
        ("query", ""),
        ("query", "a" * 301),
        ("strategy", "invalid"),
        ("result_count", -1),
        ("latency_ms", -1),
        ("latency_ms", float("inf")),
        ("latency_ms", float("nan")),
        ("cache_tier", "invalid"),
        ("schema_version", 2),
        ("event_type", "product.updated"),
        ("event_id", "invalid-uuid"),
        ("occurred_at", datetime(2026, 12, 17)),
    ],
)
def test_invalid_event(event_data, field, value):
    event_data[field] = value

    with pytest.raises(ValidationError):
        SearchEvent(**event_data)


def test_unknown_fields_rejected(event_data):
    event_data["unexpected"] = True

    with pytest.raises(ValidationError):
        SearchEvent(**event_data)


def test_optional_cache_tier(event_data):
    event_data.pop("cache_tier")

    event = SearchEvent(**event_data)

    assert event.cache_tier is None


def test_explicit_timestamp(event_data):
    timestamp = datetime.now(timezone.utc)
    event_data["occurred_at"] = timestamp

    event = SearchEvent(**event_data)

    assert event.occurred_at == timestamp


@pytest.mark.parametrize(
    "strategy",
    ["keyword", "semantic", "hybrid"],
)
def test_supported_strategies(event_data, strategy):
    event_data["strategy"] = strategy

    event = SearchEvent(**event_data)

    assert event.strategy == strategy