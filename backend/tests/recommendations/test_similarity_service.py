from decimal import Decimal
from unittest.mock import Mock
from uuid import UUID

import pytest

from opensearchpy.exceptions import TransportError

from backend.app.models.recommendation import RecommendationHit
from backend.app.recommendations.similarity_service import (
    SimilarityService,
)
from backend.app.storage.similarity_repository import (
    ProductNotFoundError,
)


SEED_ID = UUID(int=1)


def make_product(product_id=2):

    return RecommendationHit(
        product_id=UUID(int=product_id),
        sku=f"SKU-{product_id}",
        title=f"Product {product_id}",
        description="Test product",
        brand="Test Brand",
        price=Decimal("399"),
        currency="INR",
        stock=10,
        rating=4.5,
        recommendation_score=0.9,
        reason="Test recommendation",
    )


@pytest.fixture
def similarity_repository():

    repository = Mock()

    repository.get_similar.return_value = [
        make_product(2),
        make_product(3),
    ]

    repository.get_seed_product.return_value = {
        "currency": "INR"
    }

    return repository


@pytest.fixture
def popularity_repository():

    repository = Mock()

    repository.get_popular.return_value = [
        make_product(4),
        make_product(5),
    ]

    return repository


@pytest.fixture
def service(
    similarity_repository,
    popularity_repository,
):

    return SimilarityService(
        similarity_repository,
        popularity_repository,
    )


def test_successful_recommendation(service):

    response = service.recommend(SEED_ID)

    assert response.strategy == "similar"
    assert response.degraded is False
    assert response.total == 2
    assert response.seed_product_id == SEED_ID


def test_success_skips_fallback(
    service, popularity_repository
):

    service.recommend(SEED_ID)

    popularity_repository.get_popular.assert_not_called()


def test_limit_forwarded(
    service, similarity_repository
):

    service.recommend(SEED_ID, limit=5)

    similarity_repository.get_similar.assert_called_once_with(
        product_id=SEED_ID,
        limit=5,
    )


def test_empty_similarity_fallback(
    service, similarity_repository
):

    similarity_repository.get_similar.return_value = []

    response = service.recommend(SEED_ID)

    assert response.strategy == "popular"
    assert response.degraded is True
    assert response.total == 2


def test_transport_failure_fallback(
    service, similarity_repository
):

    similarity_repository.get_similar.side_effect = (
        TransportError(503, "Unavailable")
    )

    response = service.recommend(SEED_ID)

    assert response.strategy == "popular"
    assert response.degraded is True


def test_missing_product_propagates(
    service,
    similarity_repository,
    popularity_repository,
):

    similarity_repository.get_similar.side_effect = (
        ProductNotFoundError("Product not found")
    )

    with pytest.raises(ProductNotFoundError):
        service.recommend(SEED_ID)

    popularity_repository.get_popular.assert_not_called()


def test_fallback_excludes_seed(
    service,
    similarity_repository,
    popularity_repository,
):

    similarity_repository.get_similar.return_value = []

    popularity_repository.get_popular.return_value = [
        make_product(1),
        make_product(4),
        make_product(5),
    ]

    response = service.recommend(SEED_ID)

    assert [
        p.product_id.int for p in response.results
    ] == [4, 5]


def test_fallback_uses_seed_currency(
    service,
    similarity_repository,
    popularity_repository,
):

    similarity_repository.get_similar.return_value = []

    similarity_repository.get_seed_product.return_value = {
        "currency": "USD"
    }

    service.recommend(SEED_ID, limit=10)

    popularity_repository.get_popular.assert_called_once_with(
        limit=11,
        currency="USD",
    )


def test_fallback_currency_when_unavailable(
    service,
    similarity_repository,
    popularity_repository,
):

    similarity_repository.get_similar.side_effect = (
        TransportError(503, "Unavailable")
    )

    similarity_repository.get_seed_product.side_effect = (
        TransportError(503, "Unavailable")
    )

    service.recommend(
        SEED_ID,
        limit=10,
        fallback_currency="USD",
    )

    popularity_repository.get_popular.assert_called_once_with(
        limit=11,
        currency="USD",
    )


def test_fallback_limit(
    service,
    similarity_repository,
):

    similarity_repository.get_similar.return_value = []

    response = service.recommend(SEED_ID, limit=1)

    assert response.total == 1


def test_maximum_fallback_limit(
    service,
    similarity_repository,
    popularity_repository,
):

    similarity_repository.get_similar.return_value = []

    service.recommend(SEED_ID, limit=100)

    popularity_repository.get_popular.assert_called_once_with(
        limit=100,
        currency="INR",
    )


def test_empty_fallback(
    service,
    similarity_repository,
    popularity_repository,
):

    similarity_repository.get_similar.return_value = []
    popularity_repository.get_popular.return_value = []

    response = service.recommend(SEED_ID)

    assert response.results == []
    assert response.total == 0
    assert response.degraded is True


def test_fallback_failure_propagates(
    service,
    similarity_repository,
    popularity_repository,
):

    similarity_repository.get_similar.return_value = []

    popularity_repository.get_popular.side_effect = (
        RuntimeError("Database unavailable")
    )

    with pytest.raises(RuntimeError):
        service.recommend(SEED_ID)


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_limit(service, limit):

    with pytest.raises(ValueError):
        service.recommend(SEED_ID, limit=limit)


def test_latency_measurement(service):

    response = service.recommend(SEED_ID)

    assert response.took_ms >= 0