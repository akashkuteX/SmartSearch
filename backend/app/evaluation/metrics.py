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