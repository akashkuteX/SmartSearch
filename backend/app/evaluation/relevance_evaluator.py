from statistics import mean

from backend.app.evaluation.compare_search import (
    execute_search,
    MODES,
)
from backend.app.evaluation.metrics import (
    precision_at_k,
    reciprocal_rank,
)


TOP_K = 5

QUERIES = [
    "USB Type C cable",
    "wireless headphones",
    "something to charge my phone while travelling",
    "listen to music without disturbing others",
    "something to protect my phone from scratches",
]


def evaluate():

    scores = {
        mode: []
        for mode in MODES
    }

    for query in QUERIES:

        print(f"\nQuery: {query}")

        # Reuse product judgments across retrieval modes
        judgments = {}

        for mode in MODES:

            result, _ = execute_search(query, mode)

            # Reject degraded responses
            if result.get("degraded"):
                raise RuntimeError(
                    f"Degraded response: {mode}"
                )

            if result.get("mode") != mode:
                raise RuntimeError(
                    f"Unexpected response mode: {mode}"
                )

            products = result["results"][:TOP_K]

            retrieved = []
            relevant = set()

            print(f"\nMode: {mode}")

            for rank, product in enumerate(products, 1):

                product_id = product["product_id"]

                retrieved.append(product_id)

                print(f"\n{rank}. {product['title']}")
                print(f"Price: {product['price']}")

                # Reuse existing relevance judgment
                if product_id in judgments:

                    answer = judgments[product_id]

                    print(f"Previous judgment: {answer}")

                else:

                    while True:

                        answer = input(
                            "Relevant? (y/n): "
                        ).strip().lower()

                        if answer in {"y", "n"}:
                            break

                    judgments[product_id] = answer

                if answer == "y":
                    relevant.add(product_id)

            scores[mode].append({
                "precision": precision_at_k(
                    retrieved,
                    relevant,
                    TOP_K,
                ),
                "rr": reciprocal_rank(
                    retrieved,
                    relevant,
                ),
            })

    print("\n" + "=" * 50)
    print("Relevance summary")
    print("=" * 50)

    for mode, results in scores.items():

        precision = mean(
            item["precision"]
            for item in results
        )

        mrr = mean(
            item["rr"]
            for item in results
        )

        print(f"\nMode: {mode}")
        print(f"Queries evaluated: {len(results)}")
        print(f"Precision@{TOP_K}: {precision:.4f}")
        print(f"MRR@{TOP_K}: {mrr:.4f}")


if __name__ == "__main__":
    evaluate()