from datetime import datetime, timedelta, timezone

import pytest

from backend.app.models.interaction import InteractionType
from backend.app.ranking.affinity_builder import AffinityBuilder
from backend.app.storage.user_profile_repository import (
    InteractionSignal,
)


NOW = datetime(2026, 12, 18, tzinfo=timezone.utc)


def signal(
    category="USBCables",
    brand="Unknown",
    price=399,
    event_type=InteractionType.CLICK,
    age=0,
):
    return InteractionSignal(
        category=category,
        brand=brand,
        price=price,
        event_type=event_type,
        occurred_at=NOW - timedelta(days=age),
    )


@pytest.fixture
def builder():
    return AffinityBuilder()


def test_cold_start(builder):
    profile = builder.build("user-1", [], NOW)

    assert profile.is_cold_start
    assert profile.category_affinity == {}
    assert profile.brand_affinity == {}
    assert profile.preferred_price is None


def test_single_category(builder):
    profile = builder.build(
        "user-1", [signal()], NOW
    )

    assert profile.category_affinity == {"usbcables": 1.0}
    assert not profile.is_cold_start


def test_weighted_category_affinity(builder):
    interactions = [
        signal(
            category="Headphones",
            event_type=InteractionType.PURCHASE,
        ),
        signal(
            category="PowerBanks",
            event_type=InteractionType.CLICK,
        ),
    ]

    profile = builder.build("user-1", interactions, NOW)

    assert profile.category_affinity["headphones"] == pytest.approx(5 / 6)
    assert profile.category_affinity["powerbanks"] == pytest.approx(1 / 6)


def test_normalized_affinity(builder):
    interactions = [
        signal(category="Headphones"),
        signal(category="PowerBanks"),
        signal(category="USBCables"),
    ]

    profile = builder.build("user-1", interactions, NOW)

    assert sum(profile.category_affinity.values()) == pytest.approx(1)


@pytest.mark.parametrize(
    "age,expected",
    [
        (0, 1.0),
        (30, 0.5),
        (60, 0.25),
        (90, 0.125),
        (-1, 1.0),
    ],
)
def test_time_decay(builder, age, expected):
    assert builder.decay(age) == pytest.approx(expected)


def test_recent_interaction_has_more_influence(builder):
    interactions = [
        signal(category="Headphones", age=0),
        signal(category="PowerBanks", age=30),
    ]

    profile = builder.build("user-1", interactions, NOW)

    assert profile.category_affinity["headphones"] == pytest.approx(2 / 3)
    assert profile.category_affinity["powerbanks"] == pytest.approx(1 / 3)


def test_weighted_price(builder):
    interactions = [
        signal(
            price=1000,
            event_type=InteractionType.PURCHASE,
        ),
        signal(
            price=2000,
            event_type=InteractionType.CLICK,
        ),
    ]

    profile = builder.build("user-1", interactions, NOW)

    assert profile.preferred_price == pytest.approx(7000 / 6)


def test_price_time_decay(builder):
    interactions = [
        signal(price=1000, age=0),
        signal(price=2000, age=30),
    ]

    profile = builder.build("user-1", interactions, NOW)

    assert profile.preferred_price == pytest.approx(2000 / 1.5)


@pytest.mark.parametrize("brand", ["Unknown", "", "N/A", " UNKNOWN "])
def test_placeholder_brands_ignored(builder, brand):
    profile = builder.build(
        "user-1", [signal(brand=brand)], NOW
    )

    assert profile.brand_affinity == {}


def test_brand_affinity(builder):
    interactions = [
        signal(
            brand="Sony",
            event_type=InteractionType.PURCHASE,
        ),
        signal(
            brand="Samsung",
            event_type=InteractionType.CLICK,
        ),
    ]

    profile = builder.build("user-1", interactions, NOW)

    assert profile.brand_affinity["sony"] == pytest.approx(5 / 6)
    assert profile.brand_affinity["samsung"] == pytest.approx(1 / 6)


def test_category_normalization(builder):
    interactions = [
        signal(category=" USB Cables "),
        signal(category="usb cables"),
    ]

    profile = builder.build("user-1", interactions, NOW)

    assert profile.category_affinity == {"usb cables": 1.0}


def test_interaction_count(builder):
    profile = builder.build(
        "user-1", [signal(), signal(), signal()], NOW
    )

    assert profile.interaction_count == 3


def test_profile_timestamp(builder):
    profile = builder.build("user-1", [signal()], NOW)

    assert profile.updated_at == NOW


@pytest.mark.parametrize(
    "half_life",
    [0, -1, float("inf"), float("nan")],
)
def test_invalid_half_life(half_life):
    with pytest.raises(ValueError):
        AffinityBuilder(half_life_days=half_life)


def test_user_isolation(builder):
    first = builder.build(
        "user-1", [signal(category="Headphones")], NOW
    )

    second = builder.build(
        "user-2", [signal(category="PowerBanks")], NOW
    )

    assert first.category_affinity == {"headphones": 1.0}
    assert second.category_affinity == {"powerbanks": 1.0}