from backend.app.storage import database
from backend.app.storage.search_client import (
    create_search_client,
)
from backend.app.storage.vector_index import (
    VECTOR_INDEX_NAME,
)
from backend.app.storage.vector_repository import (
    VectorRepository,
)
from backend.app.storage.search_repository import (
    INDEX_ALIAS,
)


def migrate():

    client = create_search_client()

    try:
        database.open_pool()

        repository = VectorRepository(client)
        repository.refresh()

        with database.pool.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS total FROM products"
            ).fetchone()

        database_total = row["total"]
        indexed_total = repository.count_products()
        embedded_total = repository.count_embeddings()

        print("PostgreSQL products:", database_total)
        print("OpenSearch products:", indexed_total)
        print("Embedded products:", embedded_total)

        # Reject incomplete or empty migrations
        if not (
            database_total > 0
            and database_total == indexed_total
            and indexed_total == embedded_total
        ):
            raise RuntimeError(
                "Catalog validation failed"
            )

        # Verify indexed product identities and versions
        with database.pool.connection() as conn:
            with conn.cursor(name="migration_validation") as cursor:
                cursor.execute(
                    "SELECT product_id, version FROM products"
                )

                while True:
                    rows = cursor.fetchmany(128)

                    if not rows:
                        break

                    response = client.mget(
                        index=VECTOR_INDEX_NAME,
                        body={
                            "ids": [
                                str(row["product_id"])
                                for row in rows
                            ]
                        },
                        _source_includes=["version"],
                    )

                    for row, doc in zip(
                        rows, response["docs"], strict=True
                    ):
                        if (
                            not doc.get("found")
                            or doc["_source"]["version"]
                            != row["version"]
                        ):
                            raise RuntimeError(
                                "Product identity or version mismatch"
                            )

        aliases = client.indices.get_alias(
            name=INDEX_ALIAS
        )

        current_indexes = list(aliases)

        if current_indexes == [VECTOR_INDEX_NAME]:
            print("Migration already completed")
            return

        if current_indexes != ["products_v1"]:
            raise RuntimeError(
                f"Unexpected alias state: {current_indexes}"
            )

        # Switch both alias operations atomically
        response = client.indices.update_aliases(
            body={
                "actions": [
                    {
                        "remove": {
                            "index": "products_v1",
                            "alias": INDEX_ALIAS,
                        }
                    },
                    {
                        "add": {
                            "index": VECTOR_INDEX_NAME,
                            "alias": INDEX_ALIAS,
                            "is_write_index": True,
                        }
                    },
                ]
            }
        )

        if not response.get("acknowledged"):
            raise RuntimeError(
                "Alias update not acknowledged"
            )

        print("Migration completed successfully")

    finally:
        database.close_pool()
        client.close()


if __name__ == "__main__":
    migrate()