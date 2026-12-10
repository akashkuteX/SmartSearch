from decimal import Decimal
from uuid import uuid4

import pytest

from backend.app.models.product import (
    CategoryCreate,
    ProductCreate,
)
from backend.app.storage import database
from backend.app.storage.category_repository import (
    CategoryRepository,
)
from backend.app.storage.product_repository import (
    ProductRepository,
)


@pytest.fixture
def sample_product():
    database.open_pool()

    suffix = uuid4().hex
    category_id = None

    try:
        category_id = CategoryRepository().upsert_category(
            CategoryCreate(
                name="Test Footwear",
                slug=f"test-{suffix}",
            )
        )

        yield ProductCreate(
            sku=f"TEST-{suffix}",
            category_id=category_id,
            title="Running Shoes",
            brand="Nike",
            price=Decimal("79.99"),
            stock=10,
            attributes={"color": "black"},
        )

    finally:
        # Remove temporary test records
        try:
            if category_id is not None:
                with database.pool.connection() as conn:
                    conn.execute(
                        "DELETE FROM products WHERE category_id = %s",
                        (category_id,),
                    )

                    conn.execute(
                        "DELETE FROM categories WHERE category_id = %s",
                        (category_id,),
                    )
        finally:
            database.close_pool()


def test_insert_product(sample_product):
    repo = ProductRepository()

    product = repo.upsert_product(sample_product)

    assert product.product_id is not None
    assert product.version == 1
    assert product.price == Decimal("79.99")


def test_get_product(sample_product):
    repo = ProductRepository()

    product = repo.upsert_product(sample_product)
    retrieved = repo.get_product(product.product_id)

    assert retrieved == product


def test_update_product(sample_product):
    repo = ProductRepository()

    original = repo.upsert_product(sample_product)

    sample_product.price = Decimal("69.99")

    updated = repo.upsert_product(sample_product)

    assert updated.product_id == original.product_id
    assert updated.version == 2
    assert updated.price == Decimal("69.99")


def test_unchanged_product(sample_product):
    repo = ProductRepository()

    original = repo.upsert_product(sample_product)
    repeated = repo.upsert_product(sample_product)

    assert repeated.version == original.version
    assert repeated.updated_at == original.updated_at


def test_bulk_upsert(sample_product):
    repo = ProductRepository()

    products = [
        sample_product.model_copy(
            update={"sku": f"{sample_product.sku}-{i}"}
        )
        for i in range(5)
    ]

    assert repo.upsert_products(products) == 5
    assert repo.upsert_products(products) == 0

    for product in products:
        assert repo.get_by_sku(product.sku) is not None


def test_missing_product(sample_product):
    repo = ProductRepository()

    assert repo.get_product(uuid4()) is None