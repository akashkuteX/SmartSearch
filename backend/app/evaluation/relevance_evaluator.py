from statistics import mean

from backend.app.evaluation.compare_search import (
    execute_search,
)
from backend.app.evaluation.metrics import (
    precision_at_k,
    reciprocal_rank,
)


QUERIES = [
    "USB Type C cable",
    "wireless headphones",
    "something to charge my phone while travelling",
    "listen to music without disturbing others",
    "something to protect my phone from scratches",
]


def evaluate():

    scores = {
        "keyword": [],
        "semantic": [],
    }

    for query in QUERIES:

        print(f"\nQuery: {query}")

        for mode in ["keyword", "semantic"]:

            result, _ = execute_search(query, mode)

            products = result["results"]

            retrieved = []
            relevant = set()

            print(f"\nMode: {mode}")

            for rank, product in enumerate(products, 1):

                product_id = product["product_id"]

                retrieved.append(product_id)

                print(
                    f"\n{rank}. {product['title']}"
                )

                print(f"Price: {product['price']}")

                while True:
                    answer = input(
                        "Relevant? (y/n): "
                    ).strip().lower()

                    if answer in {"y", "n"}:
                        break

                if answer == "y":
                    relevant.add(product_id)

            scores[mode].append({
                "precision": precision_at_k(
                    retrieved,
                    relevant,
                    5,
                ),
                "rr": reciprocal_rank(
                    retrieved,
                    relevant,
                ),
            })

    print("\nRelevance summary:")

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
        print(f"Precision@5: {precision:.4f}")
        print(f"MRR@5: {mrr:.4f}")


if __name__ == "__main__":
    evaluate()