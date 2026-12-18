from collections import defaultdict
from math import isfinite
from uuid import UUID

from backend.app.models.search import SearchHit
from backend.app.models.user_profile import UserProfile
from backend.app.ranking.intent_ranker import IntentRanker
from backend.app.storage.ranking_repository import RankingMetadata


class PersonalizedRanker:

    def __init__(self, personalization_weight: float = 0.15):

        if (
            not isfinite(personalization_weight)
            or not 0 <= personalization_weight <= 1
        ):
            raise ValueError("Invalid personalization weight")

        self.personalization_weight = personalization_weight
        self.intent_ranker = IntentRanker()

    @staticmethod
    def price_affinity(
        price: float,
        preferred_price: float,
    ) -> float:

        if price < 0 or preferred_price < 0:
            return 0.0

        if price == preferred_price:
            return 1.0

        return min(price, preferred_price) / max(
            price, preferred_price
        )

    def affinity(
        self,
        hit: SearchHit,
        metadata: RankingMetadata,
        profile: UserProfile,
    ) -> float:

        weighted_score = 0.0
        available_weight = 0.0

        category = metadata.category.strip().casefold()
        brand = metadata.brand.strip().casefold()

        # Category preference
        if profile.category_affinity and category:
            weighted_score += 0.5 * profile.category_affinity.get(
                category, 0.0
            )
            available_weight += 0.5

        # Price preference
        if profile.preferred_price is not None:
            weighted_score += 0.3 * self.price_affinity(
                float(hit.price),
                profile.preferred_price,
            )
            available_weight += 0.3

        # Brand preference
        if (
            profile.brand_affinity
            and brand not in {"", "unknown", "n/a"}
        ):
            weighted_score += 0.2 * profile.brand_affinity.get(
                brand, 0.0
            )
            available_weight += 0.2

        if available_weight == 0:
            return 0.0

        return weighted_score / available_weight

    def rank(
        self,
        query: str,
        hits: list[SearchHit],
        metadata: dict[UUID, RankingMetadata],
        profile: UserProfile,
    ) -> list[SearchHit]:

        # Preserve global ranking for new users
        if (
            not hits
            or profile.is_cold_start
            or self.personalization_weight == 0
        ):
            return hits

        # Avoid reranking when metadata is incomplete
        if any(hit.product_id not in metadata for hit in hits):
            return hits

        intent = self.intent_ranker.understand(query)

        if intent.product_type is None:
            return hits

        tiers = defaultdict(list)

        # Group products by relevance level
        for hit in hits:
            product = metadata[hit.product_id]

            level = self.intent_ranker.score(
                intent,
                hit.title,
                product.category,
            )

            tiers[level].append(hit)

        results = []

        # Personalize within each relevance tier
        for level in sorted(tiers, reverse=True):

            candidates = tiers[level]
            count = len(candidates)
            ranked = []

            for index, hit in enumerate(candidates):

                global_score = 1.0 - index / max(count - 1, 1)

                affinity_score = self.affinity(
                    hit,
                    metadata[hit.product_id],
                    profile,
                )

                score = (
                    (1 - self.personalization_weight)
                    * global_score
                    + self.personalization_weight
                    * affinity_score
                )

                ranked.append((score, index, hit))

            ranked.sort(
                key=lambda item: (-item[0], item[1])
            )

            results.extend(
                hit for _, _, hit in ranked
            )

        return results