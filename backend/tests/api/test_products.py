from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.products import router
from backend.app.models.product import Product
from backend.app.storage.product_repository import (
    ProductRepository,
)


@pytest.fixture
def repository():
    return Mock(spec=ProductRepository)


@pytest.fixture
def client(repository):
    app = FastAPI()
    app.include_router(router)

    app.dependency_overrides[ProductRepository] = (
        lambda: repository
    )

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def product():
    now = datetime.now(timezone.utc)

    return Product(
        product_id=uuid4(),
        sku="TEST-001",
        category_id=uuid4(),
        title="Wireless Headphones",
        description="Bluetooth wireless headphones",
        brand="Test Brand",
        price=Decimal("1999.00"),
        currency="INR",
        stock=15,
        rating=Decimal("4.5"),
        review_count=120,
        image_url=None,
        attributes={
            "color": "Black",
            "connectivity": "Bluetooth",
        },
        version=1,
        created_at=now,
        updated_at=now,
    )


def test_get_product_success(
    client,
    repository,
    product,
):
    repository.get_product.return_value = product

    response = client.get(
        f"/v1/products/{product.product_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["product_id"] == str(product.product_id)
    assert data["title"] == product.title
    assert Decimal(data["price"]) == product.price
    assert data["currency"] == "INR"
    assert data["stock"] == 15
    assert data["review_count"] == 120
    assert data["attributes"]["color"] == "Black"

    repository.get_product.assert_called_once_with(
        product.product_id
    )


def test_get_product_not_found(
    client,
    repository,
):
    product_id = uuid4()

    repository.get_product.return_value = None

    response = client.get(
        f"/v1/products/{product_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"

    repository.get_product.assert_called_once_with(
        product_id
    )


def test_get_product_invalid_uuid(
    client,
    repository,
):
    response = client.get(
        "/v1/products/invalid-id"
    )

    assert response.status_code == 422

    repository.get_product.assert_not_called()


def test_excludes_internal_fields(
    client,
    repository,
    product,
):
    repository.get_product.return_value = product

    response = client.get(
        f"/v1/products/{product.product_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert "version" not in data
    assert "created_at" not in data
    assert "updated_at" not in data