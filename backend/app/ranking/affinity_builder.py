from collections import defaultdict
from datetime import datetime, timezone
from math import isfinite

from backend.app.models.interaction import INTERACTION_WEIGHTS
from backend.app.models.user_profile import UserProfile
from backend.app.storage.user_profile_repository import (
    InteractionSignal,
)


class AffinityBuilder:

    def __init__(self, half_life_days: float = 30):
        if not isfinite(half_life_days) or half_life_days <= 0:
            raise ValueError("Half-life must be positive and finite")

        self.half_life_days = half_life_days

    def decay(self, age_days: float) -> float:
        return 2 ** (
            -max(0, age_days) / self.half_life_days
        )

    @staticmethod
    def normalize(scores: dict[str, float]) -> dict[str, float]:
        total = sum(scores.values())

        if total <= 0:
            return {}

        return {
            key: value / total
            for key, value in scores.items()
        }

    def build(
        self,
        user_id: str,
        interactions: list[InteractionSignal],
        now: datetime | None = None,
    ) -> UserProfile:

        now = now or datetime.now(timezone.utc)

        categories = defaultdict(float)
        brands = defaultdict(float)

        weighted_price = 0.0
        total_weight = 0.0

        for interaction in interactions:

            age_days = (
                now - interaction.occurred_at
            ).total_seconds() / 86400

            # Combine event importance with recency
            weight = (
                INTERACTION_WEIGHTS[interaction.event_type]
                * self.decay(age_days)
            )

            category = interaction.category.strip().casefold()
            brand = interaction.brand.strip().casefold()

            if category:
                categories[category] += weight

            # Ignore missing or placeholder brands
            if brand not in {"", "unknown", "n/a"}:
                brands[brand] += weight

            weighted_price += interaction.price * weight
            total_weight += weight

        preferred_price = (
            weighted_price / total_weight
            if total_weight > 0
            else None
        )

        return UserProfile(
            user_id=user_id,
            category_affinity=self.normalize(categories),
            brand_affinity=self.normalize(brands),
            preferred_price=preferred_price,
            interaction_count=len(interactions),
            updated_at=now,
        )