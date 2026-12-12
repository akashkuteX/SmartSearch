import json
from pathlib import Path

from opensearchpy import OpenSearch
from opensearchpy.helpers import bulk


INDEX_NAME = "products_v1"
INDEX_ALIAS = "products"

MAPPING_PATH = (
    Path(__file__).resolve().parents[3]
    / "infrastructure"
    / "opensearch"
    / "products_mapping.json"
)


class SearchRepository:

    def __init__(self, client: OpenSearch):
        self.client = client

    def search(self, query: dict) -> dict:
        return self.client.search(
            index=INDEX_ALIAS,
            body=query,
        )
      
    def create_index(self):
        # Create the physical index and alias
        if not self.client.indices.exists(index=INDEX_NAME):
            mapping = json.loads(
                MAPPING_PATH.read_text(encoding="utf-8")
            )

            mapping["aliases"] = {
                INDEX_ALIAS: {"is_write_index": True}
            }

            self.client.indices.create(
                index=INDEX_NAME,
                body=mapping,
            )

    def bulk_index(self, products: list[dict]) -> int:
        # Use stable IDs and external product versions
        actions = [
            {
                "_op_type": "index",
                "_index": INDEX_ALIAS,
                "_id": product["product_id"],
                "_version": product["version"],
                "_version_type": "external_gte",
                "_source": product,
            }
            for product in products
        ]

        if not actions:
            return 0

        success, _ = bulk(
            self.client,
            actions,
            chunk_size=500,
            raise_on_error=True,
        )

        return success

    def refresh(self):
        self.client.indices.refresh(index=INDEX_ALIAS)

    def count_products(self) -> int:
        result = self.client.count(index=INDEX_ALIAS)

        return result["count"]

    def get_product(self, product_id: str) -> dict:
        result = self.client.get(
            index=INDEX_ALIAS,
            id=product_id,
        )

        return result["_source"]