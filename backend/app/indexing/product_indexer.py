from time import perf_counter

from backend.app.storage import database
from backend.app.storage.search_client import (
    create_search_client,
)
from backend.app.storage.search_repository import (
    SearchRepository,
)


PRODUCT_QUERY = """
    SELECT
        p.*,
        c.name AS category
    FROM products p
    JOIN categories c
        ON p.category_id = c.category_id
    ORDER BY p.product_id
"""


def transform_document(row: dict) -> dict:
    # Convert PostgreSQL values into JSON-compatible values
    document = dict(row)

    document["product_id"] = str(row["product_id"])
    document["category_id"] = str(row["category_id"])
    document["price"] = float(row["price"])

    document["rating"] = (
        float(row["rating"])
        if row["rating"] is not None
        else None
    )

    document["created_at"] = row["created_at"].isoformat()
    document["updated_at"] = row["updated_at"].isoformat()

    document["category_path"] = row["attributes"].get(
        "category_path",
        row["category"],
    )

    return document


def index_catalog(batch_size: int = 500):
    start = perf_counter()
    client = create_search_client()
    repository = SearchRepository(client)

    indexed = 0

    try:
        database.open_pool()
        repository.create_index()

        # Prevent legacy indexing into the vector-enabled catalog
        active_indexes = client.indices.get_alias(
            name="products"
        )

        if set(active_indexes) != {"products_v1"}:
            raise RuntimeError(
                "Legacy indexer disabled. Use vector_indexer instead."
            )

        with database.pool.connection() as conn:
            # Stream products using a server-side cursor
            with conn.cursor(name="catalog_indexing") as cursor:
                cursor.execute(PRODUCT_QUERY)

                while True:
                    rows = cursor.fetchmany(batch_size)

                    if not rows:
                        break

                    documents = [
                        transform_document(row)
                        for row in rows
                    ]

                    indexed += repository.bulk_index(documents)

        repository.refresh()

        return {
            "indexed": indexed,
            "opensearch_total": repository.count_products(),
            "duration_seconds": round(
                perf_counter() - start, 3
            ),
        }

    finally:
        database.close_pool()
        client.close()


if __name__ == "__main__":
    result = index_catalog()

    for key, value in result.items():
        print(f"{key}: {value}")