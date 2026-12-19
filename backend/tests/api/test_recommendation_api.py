from unittest.mock import Mock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError
from psycopg_pool import PoolTimeout

from backend.app.main import app
from backend.app.api.dependencies import (
    get_popularity_repository,
    get_similarity_service,
    get_personalized_service,
)
from backend.app.models.recommendation import (
    RecommendationHit,
    RecommendationResponse,
)
from backend.app.storage.similarity_repository import (
    ProductNotFoundError,
)


BASE_URL = "/v1/recommendations"
PRODUCT_ID = UUID(int=1)


def make_product(product_id=2):

    return RecommendationHit(
        product_id=UUID(int=product_id),
        sku=f"SKU-{product_id}",
        title="Test USB Cable",
        description="Test description",
        brand="Test Brand",
        price=399,
        currency="INR",
        stock=10,
        rating=4.5,
        recommendation_score=0.9,
        reason="Test recommendation",
    )


def make_response(
    strategy="personalized",
    degraded=False,
    user_id=None,
    seed_product_id=None,
):

    return RecommendationResponse(
        strategy=strategy,
        user_id=user_id,
        seed_product_id=seed_product_id,
        results=[make_product()],
        total=1,
        took_ms=10.0,
        degraded=degraded,
    )


@pytest.fixture
def popularity_repository():

    repository = Mock()

    repository.get_trending.return_value = [
        make_product()
    ]

    repository.get_popular.return_value = [
        make_product()
    ]

    return repository


@pytest.fixture
def similarity_service():

    service = Mock()

    service.recommend.return_value = make_response(
        strategy="similar",
        seed_product_id=PRODUCT_ID,
    )

    return service


@pytest.fixture
def personalized_service():

    service = Mock()

    service.recommend.return_value = make_response(
        strategy="personalized",
        user_id="test-user",
    )

    return service


@pytest.fixture
def client(
    popularity_repository,
    similarity_service,
    personalized_service,
):

    # Override dependencies without starting live infrastructure
    original_overrides = app.dependency_overrides.copy()

    app.dependency_overrides.update({
        get_popularity_repository:
            lambda: popularity_repository,
        get_similarity_service:
            lambda: similarity_service,
        get_personalized_service:
            lambda: personalized_service,
    })

    test_client = TestClient(app)

    try:
        yield test_client

    finally:
        test_client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(
            original_overrides
        )


def test_trending_success(client):

    response = client.get(
        f"{BASE_URL}/trending"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["strategy"] == "trending"
    assert data["total"] == 1
    assert data["degraded"] is False
    assert len(data["results"]) == 1


def test_trending_default_parameters(
    client,
    popularity_repository,
):

    client.get(f"{BASE_URL}/trending")

    popularity_repository.get_trending.assert_called_once_with(
        limit=20,
        days=30,
        currency="INR",
    )


def test_trending_custom_parameters(
    client,
    popularity_repository,
):

    response = client.get(
        f"{BASE_URL}/trending",
        params={
            "limit": 5,
            "days": 7,
            "currency": "usd",
        },
    )

    assert response.status_code == 200

    popularity_repository.get_trending.assert_called_once_with(
        limit=5,
        days=7,
        currency="USD",
    )


def test_trending_fallback(
    client,
    popularity_repository,
):

    popularity_repository.get_trending.return_value = []

    response = client.get(
        f"{BASE_URL}/trending"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["strategy"] == "popular"
    assert data["degraded"] is True
    assert data["total"] == 1

    popularity_repository.get_popular.assert_called_once_with(
        limit=20,
        currency="INR",
    )


def test_trending_empty_catalog(
    client,
    popularity_repository,
):

    popularity_repository.get_trending.return_value = []
    popularity_repository.get_popular.return_value = []

    response = client.get(
        f"{BASE_URL}/trending"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["results"] == []


def test_trending_database_failure(
    client,
    popularity_repository,
):

    popularity_repository.get_trending.side_effect = (
        OperationalError("Database unavailable")
    )

    response = client.get(
        f"{BASE_URL}/trending"
    )

    assert response.status_code == 503


def test_trending_pool_timeout(
    client,
    popularity_repository,
):

    popularity_repository.get_trending.side_effect = (
        PoolTimeout("Connection timeout")
    )

    response = client.get(
        f"{BASE_URL}/trending"
    )

    assert response.status_code == 503


def test_trending_fallback_database_failure(
    client,
    popularity_repository,
):

    popularity_repository.get_trending.return_value = []

    popularity_repository.get_popular.side_effect = (
        OperationalError("Database unavailable")
    )

    response = client.get(
        f"{BASE_URL}/trending"
    )

    assert response.status_code == 503


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": -1},
        {"limit": 101},
        {"days": 0},
        {"days": 91},
        {"currency": "INVALID"},
        {"currency": "12A"},
    ],
)
def test_trending_invalid_parameters(
    client,
    popularity_repository,
    params,
):

    response = client.get(
        f"{BASE_URL}/trending",
        params=params,
    )

    assert response.status_code == 422

    popularity_repository.get_trending.assert_not_called()


def test_similar_success(client):

    response = client.get(
        f"{BASE_URL}/similar/{PRODUCT_ID}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["strategy"] == "similar"
    assert data["seed_product_id"] == str(PRODUCT_ID)
    assert data["total"] == 1
    assert data["degraded"] is False


def test_similar_parameter_forwarding(
    client,
    similarity_service,
):

    response = client.get(
        f"{BASE_URL}/similar/{PRODUCT_ID}",
        params={
            "limit": 5,
            "currency": "usd",
        },
    )

    assert response.status_code == 200

    similarity_service.recommend.assert_called_once_with(
        product_id=PRODUCT_ID,
        limit=5,
        fallback_currency="USD",
    )


def test_similar_product_not_found(
    client,
    similarity_service,
):

    similarity_service.recommend.side_effect = (
        ProductNotFoundError("Product not found")
    )

    response = client.get(
        f"{BASE_URL}/similar/{PRODUCT_ID}"
    )

    assert response.status_code == 404


def test_similar_degraded_fallback(
    client,
    similarity_service,
):

    similarity_service.recommend.return_value = (
        make_response(
            strategy="popular",
            degraded=True,
            seed_product_id=PRODUCT_ID,
        )
    )

    response = client.get(
        f"{BASE_URL}/similar/{PRODUCT_ID}"
    )

    assert response.status_code == 200
    assert response.json()["strategy"] == "popular"
    assert response.json()["degraded"] is True


def test_similar_database_failure(
    client,
    similarity_service,
):

    similarity_service.recommend.side_effect = (
        OperationalError("Database unavailable")
    )

    response = client.get(
        f"{BASE_URL}/similar/{PRODUCT_ID}"
    )

    assert response.status_code == 503


def test_similar_invalid_uuid(
    client,
    similarity_service,
):

    response = client.get(
        f"{BASE_URL}/similar/invalid-uuid"
    )

    assert response.status_code == 422

    similarity_service.recommend.assert_not_called()


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"currency": "123"},
    ],
)
def test_similar_invalid_parameters(
    client,
    similarity_service,
    params,
):

    response = client.get(
        f"{BASE_URL}/similar/{PRODUCT_ID}",
        params=params,
    )

    assert response.status_code == 422

    similarity_service.recommend.assert_not_called()


def test_personalized_success(client):

    response = client.get(
        f"{BASE_URL}/personalized",
        params={"user_id": "test-user"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["strategy"] == "personalized"
    assert data["user_id"] == "test-user"
    assert data["total"] == 1
    assert data["degraded"] is False


def test_personalized_parameter_forwarding(
    client,
    personalized_service,
):

    response = client.get(
        f"{BASE_URL}/personalized",
        params={
            "user_id": "  test-user  ",
            "limit": 10,
            "currency": "usd",
        },
    )

    assert response.status_code == 200

    personalized_service.recommend.assert_called_once_with(
        user_id="test-user",
        limit=10,
        currency="USD",
    )


def test_personalized_cold_start(
    client,
    personalized_service,
):

    personalized_service.recommend.return_value = (
        make_response(
            strategy="popular",
            user_id="new-user",
        )
    )

    response = client.get(
        f"{BASE_URL}/personalized",
        params={"user_id": "new-user"},
    )

    assert response.status_code == 200
    assert response.json()["strategy"] == "popular"
    assert response.json()["degraded"] is False


def test_personalized_database_failure(
    client,
    personalized_service,
):

    personalized_service.recommend.side_effect = (
        OperationalError("Database unavailable")
    )

    response = client.get(
        f"{BASE_URL}/personalized",
        params={"user_id": "test-user"},
    )

    assert response.status_code == 503


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"user_id": ""},
        {"user_id": "   "},
        {"user_id": "x" * 129},
        {"user_id": "test-user", "limit": 0},
        {"user_id": "test-user", "limit": 101},
        {"user_id": "test-user", "currency": "123"},
    ],
)
def test_personalized_invalid_parameters(
    client,
    personalized_service,
    params,
):

    response = client.get(
        f"{BASE_URL}/personalized",
        params=params,
    )

    assert response.status_code == 422

    personalized_service.recommend.assert_not_called()


def test_recommendation_routes_registered(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert f"{BASE_URL}/trending" in paths
    assert f"{BASE_URL}/similar/{{product_id}}" in paths
    assert f"{BASE_URL}/personalized" in paths