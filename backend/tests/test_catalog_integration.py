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
from backend.app.storage.search_client import (
    create_search_client,
)
from backend.app.storage.search_repository import (
    SearchRepository,
    INDEX_ALIAS,
)
from backend.app.indexing.product_indexer import (
    transform_document,
)


@pytest.fixture
def catalog():
    database.open_pool()
    client = create_search_client()
    search_repo = SearchRepository(client)
    product_repo = ProductRepository()

    category_id = None
    product_id = None
    suffix = uuid4().hex

    try:
        search_repo.create_index()

        category_id = CategoryRepository().upsert_category(
            CategoryCreate(
                name="Integration Electronics",
                slug=f"integration-{suffix}",
            )
        )

        product = ProductCreate(
            sku=f"INTEGRATION-{suffix}",
            category_id=category_id,
            title="Wireless Bluetooth Headphones",
            description="Noise cancelling headphones",
            brand="Test Brand",
            price=Decimal("1999.99"),
            currency="INR",
            stock=20,
            rating=Decimal("4.5"),
        )

        stored = product_repo.upsert_product(product)
        product_id = stored.product_id

        yield product, stored, product_repo, search_repo

    finally:
        # Remove temporary search documents
        try:
            if product_id is not None:
                client.delete(
                    index=INDEX_ALIAS,
                    id=str(product_id),
                    ignore=[404],
                    refresh=True,
                )
        finally:
            try:
                # Remove temporary database records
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
                client.close()


def fetch_document(product_id):
    with database.pool.connection() as conn:
        row = conn.execute(
            """
            SELECT p.*, c.name AS category
            FROM products p
            JOIN categories c
                ON p.category_id = c.category_id
            WHERE p.product_id = %s
            """,
            (product_id,),
        ).fetchone()

    return transform_document(row)


def test_product_index_consistency(catalog):
    _, stored, _, search_repo = catalog

    document = fetch_document(stored.product_id)

    search_repo.bulk_index([document])

    indexed = search_repo.get_product(
        str(stored.product_id)
    )

    assert indexed["product_id"] == str(stored.product_id)
    assert indexed["sku"] == stored.sku
    assert indexed["title"] == stored.title
    assert Decimal(str(indexed["price"])) == stored.price
    assert indexed["stock"] == stored.stock
    assert indexed["version"] == stored.version
    assert indexed["category"] == "Integration Electronics"


def test_product_update_propagation(catalog):
    product, stored, product_repo, search_repo = catalog

    search_repo.bulk_index([
        fetch_document(stored.product_id)
    ])

    # Update the authoritative product
    product.price = Decimal("1499.99")
    product.stock = 15

    updated = product_repo.upsert_product(product)

    # Propagate the updated document
    search_repo.bulk_index([
        fetch_document(updated.product_id)
    ])

    indexed = search_repo.get_product(
        str(updated.product_id)
    )

    assert updated.version == 2
    assert indexed["version"] == 2
    assert indexed["price"] == 1499.99
    assert indexed["stock"] == 15


def test_cross_system_idempotency(catalog):
    product, stored, product_repo, search_repo = catalog

    for _ in range(3):
        repeated = product_repo.upsert_product(product)

        search_repo.bulk_index([
            fetch_document(repeated.product_id)
        ])

    search_repo.refresh()

    result = search_repo.client.count(
        index=INDEX_ALIAS,
        body={
            "query": {
                "term": {"sku": product.sku}
            }
        },
    )

    indexed = search_repo.get_product(
        str(stored.product_id)
    )

    assert result["count"] == 1
    assert repeated.version == 1
    assert indexed["version"] == 1