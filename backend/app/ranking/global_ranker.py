from backend.app.models.search import SearchHit
from backend.app.ranking.intent_ranker import IntentRanker
from backend.app.storage.ranking_repository import RankingMetadata


class GlobalRanker:

    def __init__(
        self,
        relevance_weight: float = 0.85,
        quality_weight: float = 0.15,
        default_rating: float = 4.09,
    ):
        if relevance_weight < 0 or quality_weight < 0:
            raise ValueError("Weights cannot be negative")

        if abs(relevance_weight + quality_weight - 1) > 1e-9:
            raise ValueError("Weights must sum to 1")

        if not 0 <= default_rating <= 5:
            raise ValueError("Invalid default rating")

        self.relevance_weight = relevance_weight
        self.quality_weight = quality_weight
        self.default_rating = default_rating
        self.intent_ranker = IntentRanker()

    def rank(
        self,
        query: str,
        hits: list[SearchHit],
        metadata: dict,
    ) -> list[SearchHit]:

        if not hits:
            return []

        intent = self.intent_ranker.understand(query)

        # Preserve retrieval ranking for unsupported queries
        if intent.product_type is None:
            return hits

        max_score = max(
            (hit.score or 0) for hit in hits
        )

        ranked = []

        for hit in hits:
            product: RankingMetadata | None = metadata.get(
                hit.product_id
            )

            level = self.intent_ranker.score(
                intent=intent,
                title=hit.title,
                category=product.category if product else None,
            )

            relevance = (
                (hit.score or 0) / max_score
                if max_score > 0
                else 0
            )

            rating = product.rating if product else hit.rating

            if rating is None:
                rating = self.default_rating

            quality = max(0.0, min(float(rating) / 5, 1.0))

            global_score = (
                self.relevance_weight * relevance
                + self.quality_weight * quality
            )

            ranked.append((level, global_score, hit))

        # Intent takes priority over product quality
        ranked.sort(
            key=lambda item: (
                -item[0],
                -item[1],
                str(item[2].product_id),
            )
        )

        return [hit for _, _, hit in ranked]