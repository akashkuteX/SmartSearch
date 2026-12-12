from time import perf_counter

from backend.app.storage import database
from backend.app.storage.search_client import (
    create_search_client,
)
from backend.app.storage.vector_index import (
    create_vector_index,
)
from backend.app.storage.vector_repository import (
    VectorRepository,
)
from backend.app.embeddings.text_builder import (
    ProductTextBuilder,
)
from backend.app.embeddings.embedding_service import (
    EmbeddingService,
    MODEL_NAME,
    MODEL_VERSION,
    EMBEDDING_DIMENSION,
)
from backend.app.indexing.product_indexer import (
    PRODUCT_QUERY,
    transform_document,
)


class VectorIndexer:

    def __init__(self, repository, embedder):
        self.repository = repository
        self.embedder = embedder

    def process_batch(self, products: list[dict]) -> dict:

        stats = {
            "processed": len(products),
            "generated": 0,
            "reused": 0,
            "skipped": 0,
            "indexed": 0,
        }

        existing = self.repository.get_existing([
            product["product_id"]
            for product in products
        ])

        pending = []
        documents = []

        for product in products:
            document = dict(product)

            content_hash = ProductTextBuilder.content_hash(
                product,
                MODEL_NAME,
                MODEL_VERSION,
            )

            previous = existing.get(
                product["product_id"], {}
            )

            vector = previous.get("embedding") or []

            # Check whether the existing vector is reusable
            reusable = (
                previous.get("embedding_hash") == content_hash
                and previous.get("embedding_model") == MODEL_NAME
                and previous.get("embedding_model_version")
                == MODEL_VERSION
                and len(vector) == EMBEDDING_DIMENSION
            )

            if (
                reusable
                and previous.get("version") == product["version"]
            ):
                stats["skipped"] += 1
                continue

            document["embedding_hash"] = content_hash
            document["embedding_model"] = MODEL_NAME
            document["embedding_model_version"] = MODEL_VERSION

            if reusable:
                document["embedding"] = vector
                documents.append(document)
                stats["reused"] += 1
            else:
                pending.append(document)

        # Generate embeddings only for changed semantic content
        if pending:
            texts = [
                ProductTextBuilder.build(document)
                for document in pending
            ]

            vectors = self.embedder.embed_batch(texts)

            for document, vector in zip(
                pending, vectors, strict=True
            ):
                document["embedding"] = vector
                documents.append(document)

            stats["generated"] = len(pending)

        stats["indexed"] = self.repository.bulk_index(
            documents
        )

        return stats


def index_catalog(batch_size: int = 128):

    start = perf_counter()

    client = create_search_client()

    totals = {
        "processed": 0,
        "generated": 0,
        "reused": 0,
        "skipped": 0,
        "indexed": 0,
    }

    try:
        database.open_pool()
        create_vector_index(client)

        repository = VectorRepository(client)
        embedder = EmbeddingService()

        indexer = VectorIndexer(
            repository,
            embedder,
        )

        with database.pool.connection() as conn:
            with conn.cursor(
                name="vector_catalog_indexing"
            ) as cursor:

                cursor.execute(PRODUCT_QUERY)

                while True:
                    rows = cursor.fetchmany(batch_size)

                    if not rows:
                        break

                    products = [
                        transform_document(row)
                        for row in rows
                    ]

                    stats = indexer.process_batch(products)

                    for key in totals:
                        totals[key] += stats[key]

                    print(
                        f"Processed: {totals['processed']} | "
                        f"Generated: {totals['generated']} | "
                        f"Reused: {totals['reused']} | "
                        f"Skipped: {totals['skipped']}"
                    )

        repository.refresh()

        totals["opensearch_total"] = (
            repository.count_products()
        )

        totals["embedded_products"] = (
            repository.count_embeddings()
        )

        totals["duration_seconds"] = round(
            perf_counter() - start, 3
        )

        return totals

    finally:
        database.close_pool()
        client.close()


if __name__ == "__main__":
    result = index_catalog()

    print("\nIndexing summary:")

    for key, value in result.items():
        print(f"{key}: {value}")