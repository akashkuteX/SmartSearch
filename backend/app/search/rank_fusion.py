from collections import defaultdict


RRF_K = 60


class ReciprocalRankFusion:

    def __init__(self, k: int = RRF_K):
        if k < 0:
            raise ValueError("k cannot be negative")

        self.k = k

    def fuse(
        self,
        rankings: list[list[str]],
    ) -> list[tuple[str, float]]:

        scores = defaultdict(float)

        for ranking in rankings:

            seen = set()

            for rank, product_id in enumerate(
                ranking, start=1
            ):

                # Prevent duplicate contributions
                if product_id in seen:
                    continue

                seen.add(product_id)

                scores[product_id] += (
                    1 / (self.k + rank)
                )

        # Sort by score with deterministic tie-breaking
        return sorted(
            scores.items(),
            key=lambda item: (-item[1], item[0]),
        )