import json
import sys

from pathlib import Path
from random import Random
from statistics import mean
from uuid import uuid4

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
from backend.app.evaluation.relevance_evaluator import (
    QUERIES,
    TOP_K,
)


DIRECTORY = Path("reports/evaluation")

POOL_PATH = DIRECTORY / "relevance_pool.json"
BATCH_PATH = DIRECTORY / "relevance_label_batch.json"
LABELS_PATH = DIRECTORY / "relevance_labels.json"
RESULTS_PATH = DIRECTORY / "relevance_results.json"


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def collect():
    dataset_id = str(uuid4())
    records = []
    randomizer = Random(42)

    batch = {
        "dataset_id": dataset_id,
        "queries": [],
    }

    for index, query in enumerate(QUERIES, start=1):
        query_id = f"Q{index}"

        pool = {}
        rankings = {}
        latencies = {}

        print(f"Collecting {query_id}: {query}")

        for mode in MODES:
            result, latency = execute_search(query, mode)

            if result.get("degraded"):
                raise RuntimeError(
                    f"Degraded response: {mode}"
                )

            if result.get("mode") != mode:
                raise RuntimeError(
                    f"Unexpected search mode: {mode}"
                )

            products = result["results"][:TOP_K]

            rankings[mode] = [
                product["product_id"]
                for product in products
            ]

            latencies[mode] = latency

            for product in products:
                pool[product["product_id"]] = product

        product_ids = list(pool)
        randomizer.shuffle(product_ids)

        records.append({
            "query_id": query_id,
            "query": query,
            "product_ids": product_ids,
            "rankings": rankings,
            "latencies": latencies,
        })

        # Export products without revealing their search modes.
        batch["queries"].append({
            "query_id": query_id,
            "query": query,
            "products": [
                {
                    "number": number,
                    "title": pool[product_id]["title"],
                    "price": pool[product_id]["price"],
                    "currency": pool[product_id]["currency"],
                    "stock": pool[product_id]["stock"],
                    "description": (
                        pool[product_id].get("description") or ""
                    )[:250],
                }
                for number, product_id in enumerate(
                    product_ids,
                    start=1,
                )
            ],
        })

    save_json(
        POOL_PATH,
        {
            "dataset_id": dataset_id,
            "records": records,
        },
    )

    save_json(BATCH_PATH, batch)

    total = sum(
        len(record["product_ids"])
        for record in records
    )

    print(f"\nQueries collected: {len(records)}")
    print(f"Products to grade: {total}")
    print(f"Upload this file: {BATCH_PATH}")


def score():
    pool = load_json(POOL_PATH)
    labels = load_json(LABELS_PATH)

    if pool["dataset_id"] != labels["dataset_id"]:
        raise ValueError(
            "Labels belong to a different evaluation run."
        )

    scores = {
        mode: []
        for mode in MODES
    }

    details = []

    for record in pool["records"]:
        query_id = record["query_id"]
        product_ids = record["product_ids"]

        grades = labels["grades"][query_id]

        if len(grades) != len(product_ids):
            raise ValueError(
                f"Incorrect label count for {query_id}"
            )

        if any(
            type(grade) is not int or grade not in {0, 1, 2}
            for grade in grades
        ):
            raise ValueError(
                f"Invalid relevance grade for {query_id}"
            )

        judgments = dict(zip(product_ids, grades))

        relevant = {
            product_id
            for product_id, grade in judgments.items()
            if grade > 0
        }

        query_scores = {}

        for mode in MODES:
            ranking = record["rankings"][mode]

            metrics = {
                "precision": precision_at_k(
                    ranking, relevant, TOP_K
                ),
                "pooled_recall": recall_at_k(
                    ranking, relevant, TOP_K
                ),
                "mrr": reciprocal_rank(
                    ranking, relevant
                ),
                "ndcg": ndcg_at_k(
                    ranking, judgments, TOP_K
                ),
                "latency_ms": record["latencies"][mode],
            }

            scores[mode].append(metrics)
            query_scores[mode] = metrics

        details.append({
            "query": record["query"],
            "judgments": judgments,
            "scores": query_scores,
        })

    summary = {}

    print("\n" + "=" * 60)
    print("SEARCH RELEVANCE SUMMARY")
    print("=" * 60)

    for mode, records in scores.items():
        averages = {
            metric: mean(
                record[metric] for record in records
            )
            for metric in records[0]
        }

        summary[mode] = averages

        print(f"\nMode: {mode.upper()}")

        for metric, value in averages.items():
            print(f"{metric}: {value:.4f}")

    save_json(
        RESULTS_PATH,
        {
            "dataset_id": pool["dataset_id"],
            "top_k": TOP_K,
            "summary": summary,
            "details": details,
        },
    )

    print(f"\nResults saved: {RESULTS_PATH}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: batch_relevance.py collect|score")
        sys.exit(1)

    if sys.argv[1] == "collect":
        collect()
    elif sys.argv[1] == "score":
        score()
    else:
        raise ValueError("Expected collect or score.")