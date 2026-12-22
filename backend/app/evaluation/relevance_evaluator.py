import json
from pathlib import Path
from random import Random
from statistics import mean

from backend.app.evaluation.compare_search import (
    execute_search,
    MODES,
)

from backend.app.evaluation.metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k,
)


TOP_K = 5

REPORT_PATH = Path(
    "reports/evaluation/search_relevance.json"
)

QUERIES = [
    "USB Type C cable",
    "wireless headphones",
    "something to charge my phone while travelling",
    "listen to music without disturbing others",
    "something to protect my phone from scratches",
    "headphones preferably wireless",
    "charge my phone without a wall socket",
]


def label_product(product: dict) -> int:
    print(f"\n{product['title']}")
    print(
        f"Price: {product['price']} "
        f"{product.get('currency', '')}"
    )
    print(f"Stock: {product.get('stock', 'Unknown')}")

    description = product.get("description") or ""

    if description:
        print(f"Description: {description[:250]}")

    while True:
        answer = input(
            "Relevance (0=irrelevant, 1=relevant, "
            "2=highly relevant): "
        ).strip()

        if answer in {"0", "1", "2"}:
            return int(answer)

        print("Enter 0, 1 or 2.")


def evaluate():
    scores = {
        mode: []
        for mode in MODES
    }

    records = []

    randomizer = Random(42)

    for query in QUERIES:
        print("\n" + "=" * 70)
        print(f"QUERY: {query}")
        print("=" * 70)

        pool = {}
        rankings = {}
        latencies = {}

        # Collect results from every search mode.
        for mode in MODES:
            result, latency = execute_search(
                query,
                mode,
            )

            if result.get("degraded"):
                raise RuntimeError(
                    f"Degraded response: {mode}"
                )

            if result.get("mode") != mode:
                raise RuntimeError(
                    f"Unexpected response mode: {mode}"
                )

            products = result["results"][:TOP_K]

            rankings[mode] = [
                product["product_id"]
                for product in products
            ]

            latencies[mode] = latency

            for product in products:
                pool[product["product_id"]] = product

        # Hide the retrieval mode during relevance judging.
        product_ids = list(pool)
        randomizer.shuffle(product_ids)

        judgments = {}

        print(
            f"\nUnique products to label: "
            f"{len(product_ids)}"
        )

        for index, product_id in enumerate(
            product_ids,
            start=1,
        ):
            print(
                f"\nProduct {index}/"
                f"{len(product_ids)}"
            )

            judgments[product_id] = label_product(
                pool[product_id]
            )

        # Use identical relevance labels across all modes.
        relevant = {
            product_id
            for product_id, grade in judgments.items()
            if grade > 0
        }

        query_scores = {}

        for mode in MODES:
            retrieved = rankings[mode]

            metrics = {
                "precision": precision_at_k(
                    retrieved,
                    relevant,
                    TOP_K,
                ),
                "pooled_recall": recall_at_k(
                    retrieved,
                    relevant,
                    TOP_K,
                ),
                "rr": reciprocal_rank(
                    retrieved,
                    relevant,
                ),
                "ndcg": ndcg_at_k(
                    retrieved,
                    judgments,
                    TOP_K,
                ),
                "latency_ms": latencies[mode],
            }

            scores[mode].append(metrics)
            query_scores[mode] = metrics

        records.append({
            "query": query,
            "judgments": judgments,
            "products": pool,
            "rankings": rankings,
            "scores": query_scores,
        })

        print("\nQUERY RESULTS")

        for mode, metrics in query_scores.items():
            print(
                f"{mode:10s} | "
                f"P@{TOP_K}: {metrics['precision']:.3f} | "
                f"NDCG@{TOP_K}: {metrics['ndcg']:.3f}"
            )

    print("\n" + "=" * 70)
    print("SEARCH RELEVANCE SUMMARY")
    print("=" * 70)

    summary = {}

    for mode, results in scores.items():
        averages = {
            metric: mean(
                result[metric]
                for result in results
            )
            for metric in results[0]
        }

        summary[mode] = averages

        print(f"\nMode: {mode}")
        print(f"Queries: {len(results)}")
        print(
            f"Precision@{TOP_K}: "
            f"{averages['precision']:.4f}"
        )
        print(
            f"Pooled Recall@{TOP_K}: "
            f"{averages['pooled_recall']:.4f}"
        )
        print(
            f"MRR@{TOP_K}: "
            f"{averages['rr']:.4f}"
        )
        print(
            f"NDCG@{TOP_K}: "
            f"{averages['ndcg']:.4f}"
        )
        print(
            f"Mean latency: "
            f"{averages['latency_ms']:.2f} ms"
        )

    report = {
        "top_k": TOP_K,
        "enrichment_enabled": False,
        "summary": summary,
        "queries": records,
    }

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORT_PATH.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(f"\nReport saved: {REPORT_PATH}")


if __name__ == "__main__":
    evaluate()