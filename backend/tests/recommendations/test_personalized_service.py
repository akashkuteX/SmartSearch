from datetime import datetime, timezone
from unittest.mock import Mock
from uuid import UUID

import pytest

from backend.app.models.recommendation import RecommendationHit
from backend.app.models.user_profile import UserProfile
from backend.app.recommendations.personalized_service import (
    PersonalizedService,
    RecommendationCandidates,
)


def make_product(product_id=1, stock=10):

    return RecommendationHit(
        product_id=UUID(int=product_id),
        sku=f"SKU-{product_id}",
        title=f"Product {product_id}",
        description="Test product",
        brand="Test Brand",
        price=399,
        currency="INR",
        stock=stock,
        rating=4.5,
        recommendation_score=0.9,
        reason="Test recommendation",
    )


def make_profile(cold=False):

    return UserProfile(
        user_id="test-user",
        category_affinity=(
            {} if cold else {
                "usbcables": 0.7,
                "headphones": 0.3,
            }
        ),
        preferred_price=None if cold else 399,
        interaction_count=0 if cold else 5,
        updated_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def service():

    profile_repository = Mock()
    affinity_builder = Mock()
    recommendation_repository = Mock()
    popularity_repository = Mock()

    profile_repository.get_interactions.return_value = []

    affinity_builder.build.return_value = make_profile()

    recommendation_repository.get_by_category.return_value = [
        make_product(1)
    ]

    recommendation_repository.get_discovery.return_value = [
        make_product(2)
    ]

    popularity_repository.get_trending.return_value = [
        make_product(3)
    ]

    popularity_repository.get_popular.return_value = [
        make_product(4)
    ]

    return PersonalizedService(
        profile_repository,
        affinity_builder,
        recommendation_repository,
        popularity_repository,
    )


def test_single_category_allocation():

    result = PersonalizedService.allocate_budget(
        {"usbcables": 1.0}
    )

    assert result == {"usbcables": 60}


def test_proportional_allocation():

    result = PersonalizedService.allocate_budget(
        {
            "usbcables": 0.7,
            "headphones": 0.3,
        }
    )

    assert result == {
        "usbcables": 42,
        "headphones": 18,
    }


def test_rounding_preserves_budget():

    result = PersonalizedService.allocate_budget(
        {"a": 1, "b": 1, "c": 1},
        budget=10,
    )

    assert result == {"a": 4, "b": 3, "c": 3}
    assert sum(result.values()) == 10


def test_maximum_preferred_categories():

    result = PersonalizedService.allocate_budget(
        {
            f"category-{i}": i + 1
            for i in range(10)
        }
    )

    assert len(result) == 5
    assert sum(result.values()) == 60


def test_empty_affinities():

    assert PersonalizedService.allocate_budget({}) == {}


def test_invalid_affinity_weights():

    result = PersonalizedService.allocate_budget(
        {
            "valid": 1,
            "zero": 0,
            "negative": -1,
            "nan": float("nan"),
            "infinite": float("inf"),
            "": 1,
        }
    )

    assert result == {"valid": 60}


@pytest.mark.parametrize("budget", [0, -1])
def test_invalid_budget(budget):

    with pytest.raises(ValueError):
        PersonalizedService.allocate_budget(
            {"a": 1},
            budget=budget,
        )


def test_small_budget():

    result = PersonalizedService.allocate_budget(
        {"a": 1, "b": 1, "c": 1},
        budget=1,
    )

    assert result == {"a": 1}


def test_known_user_candidates(service):

    candidates = service.generate_candidates("test-user")

    assert not candidates.profile.is_cold_start
    assert len(candidates.affinity) == 2
    assert len(candidates.trending) == 1
    assert len(candidates.discovery) == 1


def test_category_budgets_forwarded(service):

    service.generate_candidates("test-user")

    repository = service.recommendation_repository

    repository.get_by_category.assert_any_call(
        category="usbcables",
        limit=42,
        currency="INR",
    )

    repository.get_by_category.assert_any_call(
        category="headphones",
        limit=18,
        currency="INR",
    )


def test_discovery_excludes_known_categories(service):

    service.generate_candidates("test-user")

    service.recommendation_repository.get_discovery.assert_called_once_with(
        excluded_categories=["usbcables", "headphones"],
        limit=20,
        currency="INR",
    )


def test_trending_budget(service):

    service.generate_candidates("test-user")

    service.popularity_repository.get_trending.assert_called_once_with(
        limit=20,
        currency="INR",
    )


def test_cold_start(service):

    service.affinity_builder.build.return_value = (
        make_profile(cold=True)
    )

    candidates = service.generate_candidates("test-user")

    assert candidates.profile.is_cold_start
    assert candidates.affinity == []
    assert len(candidates.discovery) == 1


def test_cold_start_skips_category_queries(service):

    service.affinity_builder.build.return_value = (
        make_profile(cold=True)
    )

    service.generate_candidates("test-user")

    repository = service.recommendation_repository

    repository.get_by_category.assert_not_called()
    repository.get_discovery.assert_not_called()


def test_cold_start_catalog_budget(service):

    service.affinity_builder.build.return_value = (
        make_profile(cold=True)
    )

    service.generate_candidates("test-user")

    service.popularity_repository.get_popular.assert_called_once_with(
        limit=80,
        currency="INR",
    )


def test_merge_deduplicates():

    candidates = RecommendationCandidates(
        profile=make_profile(),
        affinity=[make_product(1), make_product(2)],
        trending=[make_product(1), make_product(3)],
        discovery=[make_product(2), make_product(4)],
    )

    assert [
        p.product_id.int for p in candidates.merged
    ] == [1, 2, 3, 4]


def test_merge_excludes_unavailable_products():

    candidates = RecommendationCandidates(
        profile=make_profile(),
        affinity=[make_product(1, stock=0)],
        trending=[make_product(2)],
        discovery=[make_product(3, stock=0)],
    )

    assert [
        p.product_id.int for p in candidates.merged
    ] == [2]


def test_empty_candidate_pool():

    candidates = RecommendationCandidates(
        profile=make_profile(),
        affinity=[],
        trending=[],
        discovery=[],
    )

    assert candidates.merged == []


def test_user_id_normalization(service):

    service.generate_candidates("  test-user  ")

    service.profile_repository.get_interactions.assert_called_once_with(
        "test-user"
    )


@pytest.mark.parametrize("user_id", ["", "   ", "a" * 129])
def test_invalid_user_id(service, user_id):

    with pytest.raises(ValueError):
        service.generate_candidates(user_id)


def test_currency_normalization(service):

    service.generate_candidates(
        "test-user",
        currency=" usd ",
    )

    service.popularity_repository.get_trending.assert_called_once_with(
        limit=20,
        currency="USD",
    )


@pytest.mark.parametrize("currency", ["", "US", "123", "USDD"])
def test_invalid_currency(service, currency):

    with pytest.raises(ValueError):
        service.generate_candidates(
            "test-user",
            currency=currency,
        )


def test_profile_failure_propagates(service):

    service.profile_repository.get_interactions.side_effect = (
        RuntimeError("Database unavailable")
    )

    with pytest.raises(RuntimeError):
        service.generate_candidates("test-user")

def test_recommend_response(service):

    service.ranking_repository = Mock()
    service.ranker = Mock()

    service.ranking_repository.get_metadata.return_value = {
        UUID(int=i): Mock()
        for i in [1, 2, 3]
    }

    service.ranker.rank.return_value = [
        make_product(1),
        make_product(2),
    ]

    response = service.recommend("test-user")

    assert response.strategy == "personalized"
    assert response.user_id == "test-user"
    assert response.total == 2
    assert response.degraded is False
    assert response.took_ms >= 0


def test_recommend_batch_metadata(service):

    service.ranking_repository = Mock()
    service.ranker = Mock()

    service.ranking_repository.get_metadata.return_value = {}
    service.ranker.rank.return_value = []

    service.recommend("test-user")

    service.ranking_repository.get_metadata.assert_called_once_with(
        [UUID(int=1), UUID(int=3), UUID(int=2)]
    )


def test_recommend_missing_metadata_degraded(service):

    service.ranking_repository = Mock()
    service.ranker = Mock()

    service.ranking_repository.get_metadata.return_value = {}
    service.ranker.rank.return_value = []

    response = service.recommend("test-user")

    assert response.degraded is True


def test_recommend_cold_start_strategy(service):

    service.affinity_builder.build.return_value = (
        make_profile(cold=True)
    )

    service.ranking_repository = Mock()
    service.ranker = Mock()

    service.ranking_repository.get_metadata.return_value = {
        UUID(int=3): Mock(),
        UUID(int=4): Mock(),
    }

    service.ranker.rank.return_value = [
        make_product(4)
    ]

    response = service.recommend("test-user")

    assert response.strategy == "popular"
    assert response.total == 1
    assert response.degraded is False


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_recommend_invalid_limit(service, limit):

    with pytest.raises(ValueError):
        service.recommend(
            "test-user",
            limit=limit,
        )