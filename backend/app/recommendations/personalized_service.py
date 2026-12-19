from dataclasses import dataclass
from math import floor, isfinite

from backend.app.models.recommendation import RecommendationHit
from backend.app.models.user_profile import UserProfile
from backend.app.ranking.affinity_builder import AffinityBuilder
from backend.app.storage.popularity_repository import (
    PopularityRepository,
)
from backend.app.storage.recommendation_repository import (
    RecommendationRepository,
)
from backend.app.storage.user_profile_repository import (
    UserProfileRepository,
)

from time import perf_counter

from backend.app.models.recommendation import RecommendationResponse
from backend.app.recommendations.recommendation_ranker import (
    RecommendationRanker,
)
from backend.app.storage.ranking_repository import (
    RankingRepository,
)


AFFINITY_BUDGET = 60
TRENDING_BUDGET = 20
DISCOVERY_BUDGET = 20
MAX_PREFERRED_CATEGORIES = 5


@dataclass
class RecommendationCandidates:

    profile: UserProfile

    affinity: list[RecommendationHit]
    trending: list[RecommendationHit]
    discovery: list[RecommendationHit]

    @property
    def merged(self) -> list[RecommendationHit]:

        results = []
        seen = set()

        # Preserve source priority during deduplication
        for candidates in (
            self.affinity,
            self.trending,
            self.discovery,
        ):

            for product in candidates:

                if product.product_id in seen:
                    continue

                if product.stock <= 0:
                    continue

                seen.add(product.product_id)
                results.append(product)

        return results


class PersonalizedService:

    def __init__(
        self,
        profile_repository: UserProfileRepository,
        affinity_builder: AffinityBuilder,
        recommendation_repository: RecommendationRepository,
        popularity_repository: PopularityRepository,
        ranking_repository: RankingRepository | None = None,
        ranker: RecommendationRanker | None = None,
    ):

        self.profile_repository = profile_repository
        self.affinity_builder = affinity_builder
        self.recommendation_repository = recommendation_repository
        self.popularity_repository = popularity_repository

        self.ranking_repository = (
            ranking_repository
            if ranking_repository is not None
            else RankingRepository()
        )

        self.ranker = (
            ranker
            if ranker is not None
            else RecommendationRanker()
        )

    @staticmethod
    def allocate_budget(
        affinities: dict[str, float],
        budget: int = AFFINITY_BUDGET,
    ) -> dict[str, int]:

        if budget <= 0:
            raise ValueError("Budget must be positive")

        categories = sorted(
            (
                (category, weight)
                for category, weight in affinities.items()
                if category.strip()
                and isfinite(weight)
                and weight > 0
            ),
            key=lambda item: (-item[1], item[0]),
        )[:MAX_PREFERRED_CATEGORIES]

        if not categories:
            return {}

        total_weight = sum(
            weight for _, weight in categories
        )

        exact = {
            category: budget * weight / total_weight
            for category, weight in categories
        }

        allocations = {
            category: floor(value)
            for category, value in exact.items()
        }

        remaining = budget - sum(allocations.values())

        # Distribute positions lost through rounding
        remainder_order = sorted(
            exact,
            key=lambda category: (
                -(exact[category] - allocations[category]),
                category,
            ),
        )

        for category in remainder_order[:remaining]:
            allocations[category] += 1

        return {
            category: count
            for category, count in allocations.items()
            if count > 0
        }
    def recommend(
    self,
    user_id: str,
    limit: int = 20,
    currency: str = "INR",
) -> RecommendationResponse:

        if not 1 <= limit <= 100:
            raise ValueError("Invalid recommendation limit")

        started_at = perf_counter()

        candidates = self.generate_candidates(
            user_id=user_id,
            currency=currency,
        )

        products = candidates.merged

        product_ids = [
            product.product_id
            for product in products
        ]

        # Retrieve ranking metadata in one database query
        metadata = self.ranking_repository.get_metadata(
            product_ids
        )

        results = self.ranker.rank(
            candidates=products,
            metadata=metadata,
            profile=candidates.profile,
            trending=candidates.trending,
            discovery=candidates.discovery,
            limit=limit,
        )

        return RecommendationResponse(
            strategy=(
                "popular"
                if candidates.profile.is_cold_start
                else "personalized"
            ),
            user_id=candidates.profile.user_id,
            results=results,
            total=len(results),
            took_ms=round(
                (perf_counter() - started_at) * 1000,
                2,
            ),
            degraded=any(
                product_id not in metadata
                for product_id in product_ids
            ),
        )

    def generate_candidates(
        self,
        user_id: str,
        currency: str = "INR",
    ) -> RecommendationCandidates:

        user_id = user_id.strip()

        if not user_id or len(user_id) > 128:
            raise ValueError("Invalid user ID")

        currency = currency.strip().upper()

        if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
            raise ValueError("Invalid currency")

        interactions = self.profile_repository.get_interactions(
            user_id
        )

        profile = self.affinity_builder.build(
            user_id=user_id,
            interactions=interactions,
        )

        trending = self.popularity_repository.get_trending(
            limit=TRENDING_BUDGET,
            currency=currency,
        )

        # Cold-start users have no established preferences
        if profile.is_cold_start:

            discovery = self.popularity_repository.get_popular(
                limit=80,
                currency=currency,
            )

            return RecommendationCandidates(
                profile=profile,
                affinity=[],
                trending=trending,
                discovery=discovery,
            )

        allocations = self.allocate_budget(
            profile.category_affinity
        )

        affinity = []

        for category, limit in allocations.items():

            products = self.recommendation_repository.get_by_category(
                category=category,
                limit=limit,
                currency=currency,
            )

            affinity.extend(products)

        discovery = self.recommendation_repository.get_discovery(
            excluded_categories=list(profile.category_affinity),
            limit=DISCOVERY_BUDGET,
            currency=currency,
        )

        return RecommendationCandidates(
            profile=profile,
            affinity=affinity,
            trending=trending,
            discovery=discovery,
        )