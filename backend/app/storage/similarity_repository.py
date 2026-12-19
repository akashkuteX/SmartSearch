from math import isfinite
from uuid import UUID

from opensearchpy.exceptions import NotFoundError

from backend.app.embeddings.embedding_service import (
    EMBEDDING_DIMENSION,
)
from backend.app.models.recommendation import (
    RecommendationHit,
)
from backend.app.storage.search_repository import (
    SearchRepository,
)


class ProductNotFoundError(Exception):
    pass


class SimilarityRepository:

    def __init__(self, repository: SearchRepository):
        self.repository = repository

    def get_seed_product(self, product_id: UUID) -> dict:

        try:
            return self.repository.get_product(
                str(product_id)
            )

        except NotFoundError as exc:
            # Distinguish missing documents from missing indexes
            if isinstance(exc.info, dict):
                if exc.info.get("found") is False:
                    raise ProductNotFoundError(
                        f"Product {product_id} not found"
                    ) from exc

            raise

    @staticmethod
    def is_valid_embedding(vector) -> bool:

        return (
            isinstance(vector, list)
            and len(vector) == EMBEDDING_DIMENSION
            and all(
                isinstance(value, (int, float))
                and isfinite(value)
                for value in vector
            )
            and any(value != 0 for value in vector)
        )

    @classmethod
    def build_query(
        cls,
        product_id: UUID,
        vector: list[float],
        currency: str,
        limit: int,
    ) -> dict:

        if not 1 <= limit <= 100:
            raise ValueError(
                "Limit must be between 1 and 100"
            )

        if not cls.is_valid_embedding(vector):
            raise ValueError("Invalid product embedding")

        return {
            "size": limit,
            "_source": [
                "product_id",
                "sku",
                "title",
                "description",
                "brand",
                "price",
                "currency",
                "stock",
                "rating",
                "image_url",
            ],
            "query": {
                "knn": {
                    "embedding": {
                        "vector": vector,
                        "k": limit,
                        "filter": {
                            "bool": {
                                "filter": [
                                    {
                                        "term": {
                                            "currency": currency
                                        }
                                    },
                                    {
                                        "range": {
                                            "stock": {"gt": 0}
                                        }
                                    },
                                    {
                                        "exists": {
                                            "field": "embedding"
                                        }
                                    },
                                ],
                                "must_not": [
                                    {
                                        "term": {
                                            "product_id": str(
                                                product_id
                                            )
                                        }
                                    }
                                ],
                            }
                        },
                    }
                }
            },
        }

    def get_similar(
        self,
        product_id: UUID,
        limit: int = 20,
    ) -> list[RecommendationHit]:

        if not 1 <= limit <= 100:
            raise ValueError(
                "Limit must be between 1 and 100"
            )

        seed = self.get_seed_product(product_id)

        vector = seed.get("embedding")

        if not self.is_valid_embedding(vector):
            return []

        query = self.build_query(
            product_id=product_id,
            vector=vector,
            currency=seed["currency"],
            limit=limit,
        )

        response = self.repository.search(query)

        results = []
        seen = {product_id}

        # Convert OpenSearch hits into recommendation models
        for hit in response["hits"]["hits"]:

            source = hit["_source"]

            recommendation = RecommendationHit(
                **source,
                recommendation_score=hit["_score"],
                reason="Similar to the selected product",
            )

            # Defensive filtering and deduplication
            if recommendation.product_id in seen:
                continue

            if recommendation.stock <= 0:
                continue

            if recommendation.currency != seed["currency"]:
                continue

            seen.add(recommendation.product_id)
            results.append(recommendation)

        results.sort(
            key=lambda product: (
                -product.recommendation_score,
                str(product.product_id),
            )
        )

        return results[:limit]