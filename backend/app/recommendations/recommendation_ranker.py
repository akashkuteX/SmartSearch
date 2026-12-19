from collections import Counter
from math import ceil, isfinite
from uuid import UUID

from backend.app.models.recommendation import RecommendationHit
from backend.app.models.user_profile import UserProfile
from backend.app.ranking.personalized_ranker import PersonalizedRanker
from backend.app.storage.ranking_repository import RankingMetadata


class RecommendationRanker:

    def __init__(
        self,
        exploration_ratio: float = 0.2,
        category_cap_ratio: float = 0.4,
    ):

        if not 0 <= exploration_ratio <= 1:
            raise ValueError("Invalid exploration ratio")

        if not 0 < category_cap_ratio <= 1:
            raise ValueError("Invalid category cap ratio")

        self.exploration_ratio = exploration_ratio
        self.category_cap_ratio = category_cap_ratio

    @staticmethod
    def normalize(value: float) -> float:

        if not isfinite(value):
            return 0.0

        return max(0.0, min(1.0, value))

    def score(
        self,
        product: RecommendationHit,
        metadata: RankingMetadata,
        profile: UserProfile,
        trending_scores: dict[UUID, float],
    ) -> float:

        weighted_score = 0.0
        available_weight = 0.0

        category = metadata.category.strip().casefold()
        brand = metadata.brand.strip().casefold()

        # Category affinity
        if profile.category_affinity:

            affinity = profile.category_affinity.get(
                category, 0.0
            )

            weighted_score += 0.4 * self.normalize(affinity)
            available_weight += 0.4

        # Price affinity
        if profile.preferred_price is not None:

            affinity = PersonalizedRanker.price_affinity(
                float(product.price),
                profile.preferred_price,
            )

            weighted_score += 0.2 * self.normalize(affinity)
            available_weight += 0.2

        # Product quality
        rating = (
            metadata.rating
            if metadata.rating is not None
            else 4.09
        )

        weighted_score += 0.2 * self.normalize(rating / 5)
        available_weight += 0.2

        # Trending scores are normalized separately
        if trending_scores:

            trend = trending_scores.get(
                product.product_id, 0.0
            )

            weighted_score += 0.1 * self.normalize(trend)
            available_weight += 0.1

        # Unknown brands contribute no brand affinity
        if profile.brand_affinity:

            affinity = (
                profile.brand_affinity.get(brand, 0.0)
                if brand not in {"", "unknown", "n/a"}
                else 0.0
            )

            weighted_score += 0.1 * self.normalize(affinity)
            available_weight += 0.1

        return self.normalize(
            weighted_score / available_weight
        )

    def rank(
        self,
        candidates: list[RecommendationHit],
        metadata: dict[UUID, RankingMetadata],
        profile: UserProfile,
        trending: list[RecommendationHit],
        discovery: list[RecommendationHit],
        limit: int = 20,
    ) -> list[RecommendationHit]:

        if not 1 <= limit <= 100:
            raise ValueError("Invalid recommendation limit")

        if not candidates:
            return []

        max_trending = max(
            (
                product.recommendation_score
                for product in trending
            ),
            default=0.0,
        )

        # Normalize trending scores to the range [0, 1]
        trending_scores = {
            product.product_id:
                product.recommendation_score / max_trending
            for product in trending
        } if max_trending > 0 else {}

        discovery_ids = {
            product.product_id
            for product in discovery
        }

        ranked = []
        seen = set()

        for product in candidates:

            product_id = product.product_id

            if (
                product_id in seen
                or product.stock <= 0
                or product_id not in metadata
            ):
                continue

            seen.add(product_id)

            score = self.score(
                product=product,
                metadata=metadata[product_id],
                profile=profile,
                trending_scores=trending_scores,
            )

            ranked.append(
                product.model_copy(
                    update={
                        "recommendation_score": score
                    }
                )
            )

        ranked.sort(
            key=lambda product: (
                -product.recommendation_score,
                str(product.product_id),
            )
        )

        return self.diversify(
            ranked=ranked,
            metadata=metadata,
            discovery_ids=discovery_ids,
            limit=limit,
            cold_start=profile.is_cold_start,
        )

    def diversify(
        self,
        ranked: list[RecommendationHit],
        metadata: dict[UUID, RankingMetadata],
        discovery_ids: set[UUID],
        limit: int,
        cold_start: bool = False,
    ) -> list[RecommendationHit]:

        category_cap = max(
            1,
            ceil(limit * self.category_cap_ratio),
        )

        exploration_target = (
            0 if cold_start
            else ceil(limit * self.exploration_ratio)
        )

        selected = []
        selected_ids = set()
        category_counts = Counter()

        def add(product, enforce_cap=True):

            if product.product_id in selected_ids:
                return False

            if len(selected) >= limit:
                return False

            category = metadata[
                product.product_id
            ].category.strip().casefold()

            if (
                enforce_cap
                and category_counts[category] >= category_cap
            ):
                return False

            selected.append(product)
            selected_ids.add(product.product_id)
            category_counts[category] += 1

            return True

        # Reserve positions for discovery products
        exploration_count = 0

        for product in ranked:

            if exploration_count >= exploration_target:
                break

            if product.product_id in discovery_ids:

                if add(product):
                    exploration_count += 1

        # Fill remaining positions by personalized score
        for product in ranked:

            if len(selected) >= limit:
                break

            add(product)

        # Relax category limits when candidates are insufficient
        for product in ranked:

            if len(selected) >= limit:
                break

            add(product, enforce_cap=False)

        # Present selected products in score order
        selected.sort(
            key=lambda product: (
                -product.recommendation_score,
                str(product.product_id),
            )
        )

        return selected