from collections import Counter
from datetime import datetime, timezone
from uuid import UUID

import pytest

from backend.app.models.recommendation import RecommendationHit
from backend.app.models.user_profile import UserProfile
from backend.app.recommendations.recommendation_ranker import (
    RecommendationRanker,
)
from backend.app.storage.ranking_repository import RankingMetadata


def make_product(
    product_id=1,
    price=399,
    rating=4.5,
    stock=10,
    score=0.9,
):

    return RecommendationHit(
        product_id=UUID(int=product_id),
        sku=f"SKU-{product_id}",
        title=f"Product {product_id}",
        description="Test product",
        brand="Test Brand",
        price=price,
        currency="INR",
        stock=stock,
        rating=rating,
        recommendation_score=score,
        reason="Test recommendation",
    )


def make_metadata(
    product_id=1,
    category="usbcables",
    brand="Test Brand",
    rating=4.5,
):

    return RankingMetadata(
        product_id=UUID(int=product_id),
        category=category,
        brand=brand,
        rating=rating,
        review_count=10,
    )


def make_profile(cold=False):

    return UserProfile(
        user_id="test-user",
        category_affinity={} if cold else {"usbcables": 1.0},
        preferred_price=None if cold else 399,
        interaction_count=0 if cold else 5,
        updated_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def ranker():

    return RecommendationRanker()


def test_category_affinity(ranker):

    product = make_product()
    profile = make_profile()

    preferred = ranker.score(
        product, make_metadata(), profile, {}
    )

    unrelated = ranker.score(
        product,
        make_metadata(category="headphones"),
        profile,
        {},
    )

    assert preferred > unrelated


def test_price_affinity(ranker):

    profile = make_profile()
    metadata = make_metadata()

    close = ranker.score(
        make_product(price=399),
        metadata, profile, {},
    )

    expensive = ranker.score(
        make_product(price=3999),
        metadata, profile, {},
    )

    assert close > expensive


def test_quality_affinity(ranker):

    product = make_product()
    profile = make_profile()

    high = ranker.score(
        product,
        make_metadata(rating=5),
        profile, {},
    )

    low = ranker.score(
        product,
        make_metadata(rating=2),
        profile, {},
    )

    assert high > low


def test_trending_affinity(ranker):

    product = make_product()
    metadata = make_metadata()
    profile = make_profile()

    trending = ranker.score(
        product, metadata, profile,
        {product.product_id: 1.0},
    )

    non_trending = ranker.score(
        product, metadata, profile,
        {UUID(int=2): 1.0},
    )

    assert trending > non_trending


def test_brand_affinity(ranker):

    product = make_product()
    profile = make_profile()

    profile.brand_affinity = {"test brand": 1.0}

    preferred = ranker.score(
        product,
        make_metadata(brand="Test Brand"),
        profile, {},
    )

    unrelated = ranker.score(
        product,
        make_metadata(brand="Other Brand"),
        profile, {},
    )

    assert preferred > unrelated


def test_missing_rating(ranker):

    score = ranker.score(
        make_product(),
        make_metadata(rating=None),
        make_profile(cold=True),
        {},
    )

    assert score == pytest.approx(4.09 / 5)


def test_missing_signals_redistribute_weights(ranker):

    score = ranker.score(
        make_product(),
        make_metadata(rating=5),
        make_profile(),
        {},
    )

    assert score == pytest.approx(1.0)


def test_cold_start_quality_score(ranker):

    score = ranker.score(
        make_product(),
        make_metadata(rating=4.5),
        make_profile(cold=True),
        {},
    )

    assert score == pytest.approx(0.9)


@pytest.mark.parametrize(
    "value, expected",
    [
        (-1, 0),
        (2, 1),
        (0.5, 0.5),
        (float("nan"), 0),
        (float("inf"), 0),
    ],
)
def test_normalization(ranker, value, expected):

    assert ranker.normalize(value) == expected


def test_empty_candidates(ranker):

    assert ranker.rank(
        [], {}, make_profile(), [], []
    ) == []


def test_duplicate_candidates(ranker):

    product = make_product()

    results = ranker.rank(
        [product, product],
        {product.product_id: make_metadata()},
        make_profile(),
        [], [],
    )

    assert len(results) == 1


def test_out_of_stock_excluded(ranker):

    product = make_product(stock=0)

    results = ranker.rank(
        [product],
        {product.product_id: make_metadata()},
        make_profile(),
        [], [],
    )

    assert results == []


def test_missing_metadata_excluded(ranker):

    results = ranker.rank(
        [make_product()],
        {},
        make_profile(),
        [], [],
    )

    assert results == []


def test_original_candidate_not_mutated(ranker):

    product = make_product(score=0.2)

    results = ranker.rank(
        [product],
        {product.product_id: make_metadata()},
        make_profile(),
        [], [],
    )

    assert product.recommendation_score == 0.2
    assert results[0].recommendation_score != 0.2


def test_deterministic_order(ranker):

    products = [
        make_product(3),
        make_product(1),
        make_product(2),
    ]

    metadata = {
        p.product_id: make_metadata(p.product_id.int)
        for p in products
    }

    results = ranker.rank(
        products, metadata,
        make_profile(), [], [],
    )

    assert [
        p.product_id.int for p in results
    ] == [1, 2, 3]


def make_candidate_pool():

    products = []
    metadata = {}
    discovery = []

    for i in range(1, 41):

        product = make_product(i)

        if i <= 20:
            category = "usbcables"
        elif i <= 30:
            category = "headphones"
        else:
            category = "smartwatches"

        products.append(product)

        metadata[product.product_id] = make_metadata(
            product_id=i,
            category=category,
        )

        if i > 20:
            discovery.append(product)

    return products, metadata, discovery


def test_category_cap(ranker):

    products, metadata, discovery = make_candidate_pool()

    results = ranker.rank(
        products, metadata,
        make_profile(), [], discovery,
        limit=20,
    )

    counts = Counter(
        metadata[p.product_id].category
        for p in results
    )

    assert len(results) == 20
    assert max(counts.values()) <= 8


def test_exploration_quota():

    ranker = RecommendationRanker(
        exploration_ratio=0.2,
        category_cap_ratio=1.0,
    )

    products, metadata, discovery = make_candidate_pool()

    results = ranker.rank(
        products, metadata,
        make_profile(), [], discovery,
        limit=20,
    )

    discovery_ids = {
        p.product_id for p in discovery
    }

    assert sum(
        p.product_id in discovery_ids
        for p in results
    ) >= 4


def test_category_cap_relaxation(ranker):

    products = [
        make_product(i)
        for i in range(1, 21)
    ]

    metadata = {
        p.product_id: make_metadata(p.product_id.int)
        for p in products
    }

    results = ranker.rank(
        products, metadata,
        make_profile(), [], [],
        limit=20,
    )

    assert len(results) == 20


def test_insufficient_candidates(ranker):

    products = [
        make_product(i)
        for i in range(1, 4)
    ]

    metadata = {
        p.product_id: make_metadata(p.product_id.int)
        for p in products
    }

    results = ranker.rank(
        products, metadata,
        make_profile(), [], [],
        limit=20,
    )

    assert len(results) == 3


def test_descending_score_order(ranker):

    products, metadata, discovery = make_candidate_pool()

    results = ranker.rank(
        products, metadata,
        make_profile(), [], discovery,
    )

    scores = [
        p.recommendation_score for p in results
    ]

    assert scores == sorted(scores, reverse=True)


def test_cold_start_skips_exploration_quota():

    ranker = RecommendationRanker(
        exploration_ratio=1.0,
        category_cap_ratio=1.0,
    )

    products, metadata, discovery = make_candidate_pool()

    results = ranker.rank(
        products, metadata,
        make_profile(cold=True),
        [], discovery,
        limit=5,
    )

    assert [
        p.product_id.int for p in results
    ] == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_limit(ranker, limit):

    with pytest.raises(ValueError):
        ranker.rank(
            [], {}, make_profile(),
            [], [], limit=limit,
        )


@pytest.mark.parametrize("ratio", [-0.1, 1.1, float("nan")])
def test_invalid_exploration_ratio(ratio):

    with pytest.raises(ValueError):
        RecommendationRanker(exploration_ratio=ratio)


@pytest.mark.parametrize("ratio", [0, -0.1, 1.1])
def test_invalid_category_cap(ratio):

    with pytest.raises(ValueError):
        RecommendationRanker(category_cap_ratio=ratio)