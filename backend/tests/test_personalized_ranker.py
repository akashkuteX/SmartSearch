from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from backend.app.models.search import SearchHit
from backend.app.models.user_profile import UserProfile
from backend.app.ranking.personalized_ranker import PersonalizedRanker
from backend.app.storage.ranking_repository import RankingMetadata


def make_hit(title, price=399):
    return SearchHit(
        product_id=uuid4(),
        sku=str(uuid4()),
        title=title,
        description="",
        brand="Unknown",
        price=Decimal(str(price)),
        currency="INR",
        stock=10,
        rating=4.0,
        score=0.02,
    )


def make_metadata(hit, category="USBCables", brand="Unknown"):
    return RankingMetadata(
        product_id=hit.product_id,
        category=category,
        brand=brand,
        rating=4.0,
        review_count=0,
    )


def make_profile(**kwargs):
    data = {
        "user_id": "user-1",
        "category_affinity": {"usbcables": 1.0},
        "preferred_price": 399,
        "interaction_count": 5,
        "updated_at": datetime.now(timezone.utc),
    }

    data.update(kwargs)

    return UserProfile(**data)


@pytest.fixture
def ranker():
    return PersonalizedRanker()


@pytest.mark.parametrize(
    "price,preferred,expected",
    [
        (399, 399, 1.0),
        (200, 400, 0.5),
        (800, 400, 0.5),
        (0, 400, 0.0),
        (0, 0, 1.0),
        (-1, 400, 0.0),
    ],
)
def test_price_affinity(ranker, price, preferred, expected):
    assert ranker.price_affinity(
        price, preferred
    ) == pytest.approx(expected)


def test_cold_start(ranker):
    hits = [
        make_hit("USB Cable A", 999),
        make_hit("USB Cable B", 399),
    ]

    profile = make_profile(interaction_count=0)

    assert ranker.rank(
        "usb cable", hits, {}, profile
    ) == hits


def test_empty_candidates(ranker):
    assert ranker.rank(
        "usb cable", [], {}, make_profile()
    ) == []


def test_matching_affinity(ranker):
    hit = make_hit("USB Cable", 399)

    score = ranker.affinity(
        hit,
        make_metadata(hit),
        make_profile(),
    )

    assert score == pytest.approx(1.0)


def test_unknown_brand_ignored(ranker):
    hit = make_hit("USB Cable", 399)

    profile = make_profile(
        brand_affinity={"sony": 1.0}
    )

    score = ranker.affinity(
        hit, make_metadata(hit), profile
    )

    assert score == pytest.approx(1.0)


def test_brand_preference(ranker):
    hit = make_hit("USB Cable", 399)

    profile = make_profile(
        brand_affinity={"sony": 1.0}
    )

    sony = ranker.affinity(
        hit, make_metadata(hit, brand="Sony"), profile
    )

    samsung = ranker.affinity(
        hit, make_metadata(hit, brand="Samsung"), profile
    )

    assert sony > samsung


def test_search_intent_preserved():
    ranker = PersonalizedRanker(
        personalization_weight=1.0
    )

    headphones = make_hit("Wireless Headphones", 5000)
    cable = make_hit("USB Cable", 399)

    metadata = {
        headphones.product_id: make_metadata(
            headphones, "In-Ear"
        ),
        cable.product_id: make_metadata(cable),
    }

    result = ranker.rank(
        "wireless headphones",
        [headphones, cable],
        metadata,
        make_profile(),
    )

    assert result[0].product_id == headphones.product_id


def test_personalization_changes_order(ranker):
    hits = [
        make_hit(f"USB Cable {i}", 10000)
        for i in range(20)
    ]

    preferred = make_hit("USB Cable Preferred", 399)

    hits[1] = preferred

    metadata = {
        hit.product_id: make_metadata(hit)
        for hit in hits
    }

    result = ranker.rank(
        "usb cable", hits, metadata, make_profile()
    )

    assert result[0].product_id == preferred.product_id


def test_missing_metadata_preserves_order(ranker):
    hits = [make_hit("USB Cable A"), make_hit("USB Cable B")]

    assert ranker.rank(
        "usb cable", hits, {}, make_profile()
    ) == hits


def test_unknown_query_preserves_order(ranker):
    hits = [make_hit("Product A"), make_hit("Product B")]

    metadata = {
        hit.product_id: make_metadata(hit)
        for hit in hits
    }

    assert ranker.rank(
        "something useful", hits, metadata, make_profile()
    ) == hits


def test_original_scores_preserved(ranker):
    hit = make_hit("USB Cable")

    result = ranker.rank(
        "usb cable",
        [hit],
        {hit.product_id: make_metadata(hit)},
        make_profile(),
    )

    assert result[0].score == hit.score


def test_disabled_personalization():
    ranker = PersonalizedRanker(
        personalization_weight=0
    )

    hits = [make_hit("USB Cable")]

    assert ranker.rank(
        "usb cable", hits, {}, make_profile()
    ) == hits


@pytest.mark.parametrize(
    "weight", [-1, 1.1, float("inf"), float("nan")]
)
def test_invalid_weight(weight):
    with pytest.raises(ValueError):
        PersonalizedRanker(personalization_weight=weight)