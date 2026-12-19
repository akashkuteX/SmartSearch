import logging
from time import perf_counter
from uuid import UUID

from opensearchpy.exceptions import TransportError

from backend.app.models.recommendation import (
    RecommendationResponse,
)
from backend.app.storage.popularity_repository import (
    PopularityRepository,
)
from backend.app.storage.similarity_repository import (
    SimilarityRepository,
    ProductNotFoundError,
)


logger = logging.getLogger(__name__)


class SimilarityService:

    def __init__(
        self,
        similarity_repository: SimilarityRepository,
        popularity_repository: PopularityRepository,
    ):

        self.similarity_repository = similarity_repository
        self.popularity_repository = popularity_repository

    def recommend(
        self,
        product_id: UUID,
        limit: int = 20,
        fallback_currency: str = "INR",
    ) -> RecommendationResponse:

        if not 1 <= limit <= 100:
            raise ValueError(
                "Limit must be between 1 and 100"
            )

        started_at = perf_counter()

        degraded = False
        strategy = "similar"

        try:

            results = self.similarity_repository.get_similar(
                product_id=product_id,
                limit=limit,
            )

        except ProductNotFoundError:
            raise

        except TransportError:

            logger.exception(
                "Similarity retrieval failed"
            )

            results = []
            degraded = True

        # Use catalog recommendations when similarity is unavailable
        if not results:

            degraded = True
            strategy = "popular"

            try:
                seed = self.similarity_repository.get_seed_product(
                    product_id
                )
                fallback_currency = seed["currency"]

            except ProductNotFoundError:
                raise

            except TransportError:
                pass

            candidates = self.popularity_repository.get_popular(
                limit=min(limit + 1, 100),
                currency=fallback_currency,
            )

            results = [
                product
                for product in candidates
                if product.product_id != product_id
            ][:limit]

        return RecommendationResponse(
            strategy=strategy,
            seed_product_id=product_id,
            results=results,
            total=len(results),
            took_ms=round(
                (perf_counter() - started_at) * 1000,
                2,
            ),
            degraded=degraded,
        )