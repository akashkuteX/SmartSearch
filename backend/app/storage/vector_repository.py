from opensearchpy import OpenSearch
from opensearchpy.helpers import bulk

from backend.app.storage.vector_index import (
    VECTOR_INDEX_NAME,
)


class VectorRepository:

    def __init__(self, client: OpenSearch):
        self.client = client

    def get_existing(
        self,
        product_ids: list[str],
    ) -> dict:

        if not product_ids:
            return {}

        # Fetch existing embedding metadata in one request
        response = self.client.mget(
            index=VECTOR_INDEX_NAME,
            body={"ids": product_ids},
            _source_includes=[
                "version",
                "embedding",
                "embedding_hash",
                "embedding_model",
                "embedding_model_version",
            ],
        )

        return {
            doc["_id"]: doc["_source"]
            for doc in response["docs"]
            if doc.get("found")
        }

    def bulk_index(self, products: list[dict]) -> int:

        if not products:
            return 0

        # Reject writes older than the indexed product version
        actions = [
            {
                "_op_type": "index",
                "_index": VECTOR_INDEX_NAME,
                "_id": product["product_id"],
                "_version": product["version"],
                "_version_type": "external_gte",
                "_source": product,
            }
            for product in products
        ]

        success, _ = bulk(
            self.client,
            actions,
            chunk_size=128,
            raise_on_error=True,
        )

        return success

    def refresh(self):
        self.client.indices.refresh(
            index=VECTOR_INDEX_NAME
        )

    def count_products(self) -> int:
        return self.client.count(
            index=VECTOR_INDEX_NAME
        )["count"]

    def count_embeddings(self) -> int:
        return self.client.count(
            index=VECTOR_INDEX_NAME,
            body={
                "query": {
                    "exists": {
                        "field": "embedding"
                    }
                }
            },
        )["count"]