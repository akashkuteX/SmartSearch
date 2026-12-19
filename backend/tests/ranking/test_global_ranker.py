from decimal import Decimal
from uuid import uuid4

import pytest

from backend.app.models.search import SearchHit
from backend.app.ranking.global_ranker import GlobalRanker
from backend.app.storage.ranking_repository import RankingMetadata


def make_hit(title, score=0.02, rating=4.0):
    return SearchHit(
        product_id=uuid4(),
        sku=str(uuid4()),
        title=title,
        description="",
        brand="Unknown",
        price=Decimal("1000"),
        currency="INR",
        stock=10,
        rating=rating,
        score=score,
    )


def make_metadata(hit, category):
    return RankingMetadata(
        product_id=hit.product_id,
        category=category,
        brand=hit.brand,
        rating=hit.rating,
        review_count=0,
    )


@pytest.fixture
def ranker():
    return GlobalRanker()


def test_empty_candidates(ranker):
    assert ranker.rank("headphones", [], {}) == []


def test_correct_category_wins(ranker):
    mouse = make_hit("Wireless Mouse", 0.03, 5.0)
    headphones = make_hit("Wireless Headphones", 0.01, 3.5)

    metadata = {
        mouse.product_id: make_metadata(mouse, "Mice"),
        headphones.product_id: make_metadata(headphones, "In-Ear"),
    }

    result = ranker.rank(
        "wireless headphones",
        [mouse, headphones],
        metadata,
    )

    assert result[0].product_id == headphones.product_id


def test_correct_attribute_wins(ranker):
    wired = make_hit("Wired Headphones", 0.03, 5.0)
    wireless = make_hit("Bluetooth Headphones", 0.01, 3.5)

    metadata = {
        wired.product_id: make_metadata(wired, "In-Ear"),
        wireless.product_id: make_metadata(wireless, "In-Ear"),
    }

    result = ranker.rank(
        "wireless headphones",
        [wired, wireless],
        metadata,
    )

    assert result[0].product_id == wireless.product_id


def test_quality_breaks_relevance_tie(ranker):
    low = make_hit("Wireless Headphones A", 0.02, 3.0)
    high = make_hit("Wireless Headphones B", 0.02, 4.8)

    metadata = {
        low.product_id: make_metadata(low, "In-Ear"),
        high.product_id: make_metadata(high, "In-Ear"),
    }

    result = ranker.rank(
        "wireless headphones", [low, high], metadata
    )

    assert result[0].product_id == high.product_id


def test_relevance_dominates_quality(ranker):
    relevant = make_hit("Wireless Headphones A", 0.03, 3.0)
    less_relevant = make_hit("Wireless Headphones B", 0.01, 5.0)

    metadata = {
        relevant.product_id: make_metadata(relevant, "In-Ear"),
        less_relevant.product_id: make_metadata(
            less_relevant, "In-Ear"
        ),
    }

    result = ranker.rank(
        "wireless headphones",
        [less_relevant, relevant],
        metadata,
    )

    assert result[0].product_id == relevant.product_id


def test_unknown_query_preserves_order(ranker):
    hits = [
        make_hit("Product A", 0.01),
        make_hit("Product B", 0.03),
    ]

    assert ranker.rank("something affordable", hits, {}) == hits


def test_missing_metadata(ranker):
    hit = make_hit("Wireless Headphones")

    assert ranker.rank("wireless headphones", [hit], {}) == [hit]


def test_missing_rating(ranker):
    hit = make_hit("Wireless Headphones", rating=None)

    metadata = {
        hit.product_id: make_metadata(hit, "In-Ear"),
    }

    assert ranker.rank(
        "wireless headphones", [hit], metadata
    ) == [hit]


def test_zero_relevance_scores(ranker):
    low = make_hit("Wireless Headphones A", 0, 3.0)
    high = make_hit("Wireless Headphones B", 0, 5.0)

    metadata = {
        low.product_id: make_metadata(low, "In-Ear"),
        high.product_id: make_metadata(high, "In-Ear"),
    }

    result = ranker.rank(
        "wireless headphones", [low, high], metadata
    )

    assert result[0].product_id == high.product_id


def test_original_scores_preserved(ranker):
    hit = make_hit("Wireless Headphones", 0.025)

    metadata = {
        hit.product_id: make_metadata(hit, "In-Ear"),
    }

    result = ranker.rank(
        "wireless headphones", [hit], metadata
    )

    assert result[0].score == 0.025


def test_no_candidates_removed(ranker):
    hits = [
        make_hit("Wireless Mouse"),
        make_hit("Wired Headphones"),
        make_hit("Wireless Headphones"),
    ]

    result = ranker.rank("wireless headphones", hits, {})

    assert len(result) == len(hits)
    assert {h.product_id for h in result} == {
        h.product_id for h in hits
    }


def test_deterministic_tie_breaking(ranker):
    first = make_hit("Wireless Headphones A")
    second = make_hit("Wireless Headphones B")

    metadata = {
        first.product_id: make_metadata(first, "In-Ear"),
        second.product_id: make_metadata(second, "In-Ear"),
    }

    result1 = ranker.rank(
        "wireless headphones", [first, second], metadata
    )

    result2 = ranker.rank(
        "wireless headphones", [second, first], metadata
    )

    assert result1 == result2


@pytest.mark.parametrize(
    "relevance,quality",
    [
        (-0.1, 1.1),
        (1.1, -0.1),
        (0.5, 0.3),
        (0.8, 0.5),
    ],
)
def test_invalid_weights(relevance, quality):
    with pytest.raises(ValueError):
        GlobalRanker(
            relevance_weight=relevance,
            quality_weight=quality,
        )


@pytest.mark.parametrize("rating", [-1, 6])
def test_invalid_default_rating(rating):
    with pytest.raises(ValueError):
        GlobalRanker(default_rating=rating)