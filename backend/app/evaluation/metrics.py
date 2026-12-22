from math import log2


def precision_at_k(
    retrieved: list[str],
    relevant: set[str],
    k: int,
) -> float:
    if k <= 0:
        return 0.0

    matches = set(retrieved[:k]) & relevant
    return len(matches) / k


def recall_at_k(
    retrieved: list[str],
    relevant: set[str],
    k: int,
) -> float:
    if not relevant or k <= 0:
        return 0.0

    matches = set(retrieved[:k]) & relevant
    return len(matches) / len(relevant)


def reciprocal_rank(
    retrieved: list[str],
    relevant: set[str],
) -> float:
    for rank, product_id in enumerate(retrieved, start=1):
        if product_id in relevant:
            return 1 / rank

    return 0.0


def mean_reciprocal_rank(
    rankings: list[tuple[list[str], set[str]]],
) -> float:
    if not rankings:
        return 0.0

    return sum(
        reciprocal_rank(retrieved, relevant)
        for retrieved, relevant in rankings
    ) / len(rankings)


def dcg_at_k(
    retrieved: list[str],
    judgments: dict[str, int],
    k: int,
) -> float:
    if k <= 0:
        return 0.0

    score = 0.0
    seen = set()

    for rank, product_id in enumerate(
        retrieved[:k],
        start=1,
    ):
        # Duplicate results must not inflate relevance.
        if product_id in seen:
            continue

        seen.add(product_id)

        grade = judgments.get(product_id, 0)

        gain = (2 ** grade) - 1

        score += gain / log2(rank + 1)

    return score


def ndcg_at_k(
    retrieved: list[str],
    judgments: dict[str, int],
    k: int,
) -> float:
    if k <= 0 or not judgments:
        return 0.0

    # Construct the best possible ranking.
    ideal_ranking = sorted(
        judgments,
        key=judgments.get,
        reverse=True,
    )

    ideal_score = dcg_at_k(
        ideal_ranking,
        judgments,
        k,
    )

    if ideal_score == 0:
        return 0.0

    actual_score = dcg_at_k(
        retrieved,
        judgments,
        k,
    )

    return actual_score / ideal_score