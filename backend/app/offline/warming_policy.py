from dataclasses import dataclass
from math import ceil

from backend.app.models.analytics import HotQuery


@dataclass
class WarmingPlan:
    l1: list[HotQuery]
    l2: list[HotQuery]
    semantic: list[HotQuery]


class CacheWarmingPolicy:

    def __init__(
        self,
        l1_ratio: float = 0.05,
        l2_ratio: float = 0.20,
    ):
        if not 0 < l1_ratio <= l2_ratio <= 1:
            raise ValueError("Invalid cache warming ratios")

        self.l1_ratio = l1_ratio
        self.l2_ratio = l2_ratio

    def build(self, queries: list[HotQuery]) -> WarmingPlan:

        # Rank queries deterministically
        ranked = sorted(
            queries,
            key=lambda query: (
                -query.frequency,
                -query.last_searched_at.timestamp(),
                query.query_key,
            ),
        )

        total = len(ranked)

        l1_count = ceil(total * self.l1_ratio)
        l2_count = ceil(total * self.l2_ratio)

        return WarmingPlan(
            l1=ranked[:l1_count],
            l2=ranked[:l2_count],
            semantic=ranked,
        )