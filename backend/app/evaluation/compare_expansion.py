import json
from time import perf_counter
from urllib.parse import urlencode
from urllib.request import urlopen

from backend.app.core.config import settings
from backend.app.llm.gateway import LLMGateway
from backend.app.llm.ollama_provider import OllamaProvider
from backend.app.models.query_plan import (
    ExpansionCandidate,
    ExpansionSelection,
)
from backend.app.models.query_understanding import QueryIntent
from backend.app.llm.prompts.query_expansion import (
    SYSTEM_PROMPT,
    build_user_prompt,
)
from backend.app.search.expansion_guardrails import (
    ExpansionGuardrails,
)
from backend.app.search.query_understanding_service import (
    QueryUnderstandingService,
)


BASE_URL = "http://127.0.0.1:8001/v1/search"

QUERIES = [
    "something to charge my phone while travelling",
    "device to connect my laptop to a monitor",
    "something to protect my phone from scratches",
    "something to listen to music privately",
    "wireless headphones under 2000 rupees",
    "charge my phone without a wall socket",
    "wired headphones",
    "headphones preferably wireless",
]


def elapsed_ms(start):
    return (perf_counter() - start) * 1000


def retrieve_candidates(query):
    params = urlencode({
        "q": query,
        "mode": "semantic",
        "page_size": 10,
        "enrich": "false",
    })

    with urlopen(
        f"{BASE_URL}?{params}",
        timeout=30,
    ) as response:
        data = json.load(response)

    if data["degraded"]:
        raise RuntimeError("Degraded candidate retrieval")

    candidates = []
    seen = set()

    # Match production candidate construction
    for product in data["results"]:
        product_id = product["product_id"]
        title = product["title"].strip()

        if product_id in seen or not title:
            continue

        seen.add(product_id)

        candidates.append(
            ExpansionCandidate(
                product_id=product_id,
                title=title[:200],
                description=(
                    product.get("description") or ""
                ).strip()[:200],
                score=product.get("score"),
            )
        )

    return candidates


def select_candidates(gateway, understanding, candidates):
    if not candidates:
        return []

    if understanding.intent == QueryIntent.UNKNOWN:
        return []

    selection = gateway.generate_structured(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=build_user_prompt(
            understanding, candidates
        ),
        response_model=ExpansionSelection,
    )

    candidate_map = {
        candidate.product_id: candidate
        for candidate in candidates
    }

    # Reject ungrounded selections
    if any(
        product_id not in candidate_map
        for product_id in selection.selected_product_ids
    ):
        print("Invalid selection: unknown product ID")
        return []

    return [
        candidate_map[product_id]
        for product_id in selection.selected_product_ids
    ]


def label_candidates(candidates):
    print("\nCANDIDATES")

    for index, candidate in enumerate(candidates, 1):
        print(f"{index}. {candidate.title}")

    while True:
        answer = input(
            "\nEnter relevant product numbers (e.g. 1,3,5), "
            "'all' or 'none': "
        ).strip().lower()

        if answer == "all":
            return {c.product_id for c in candidates}

        if answer == "none":
            return set()

        try:
            indices = {
                int(value.strip())
                for value in answer.split(",")
            }

            if all(1 <= i <= len(candidates) for i in indices):
                return {
                    candidates[i - 1].product_id
                    for i in indices
                }

        except ValueError:
            pass

        print("Invalid input. Try again.")

def relevant_count(candidates, relevant_ids):
    return sum(
        candidate.product_id in relevant_ids
        for candidate in candidates
    )


def precision(candidates, relevant_ids):
    if not candidates:
        return 0.0

    return relevant_count(
        candidates, relevant_ids
    ) / len(candidates)


def print_summary(records):
    print("\n" + "=" * 70)
    print("COMPARATIVE EVALUATION SUMMARY")
    print("=" * 70)

    for stage in ("retrieved", "selected", "validated"):
        total = sum(
            record[f"{stage}_count"]
            for record in records
        )

        relevant = sum(
            record[f"{stage}_relevant"]
            for record in records
        )

        micro = relevant / total if total else 0

        macro = sum(
            record[f"{stage}_precision"]
            for record in records
        ) / len(records)

        empty = sum(
            record[f"{stage}_count"] == 0
            for record in records
        )

        print(f"\n{stage.upper()}")
        print(f"Total products: {total}")
        print(f"Relevant products: {relevant}")
        print(f"Micro precision: {micro:.2%}")
        print(f"Macro precision: {macro:.2%}")
        print(f"Empty selections: {empty}/{len(records)}")

    print("\nAVERAGE LATENCY")

    for key in (
        "understanding_ms",
        "retrieval_ms",
        "expansion_ms",
        "guardrail_ms",
        "total_ms",
    ):
        average = sum(
            record[key] for record in records
        ) / len(records)

        print(f"{key}: {average:.2f} ms")

    rejected = sum(
        record["selected_count"] - record["validated_count"]
        for record in records
    )

    relevant_removed = sum(
        record["selected_relevant"]
        - record["validated_relevant"]
        for record in records
    )

    print(f"\nRejected alternatives: {rejected}")
    print(f"Relevant alternatives removed: {relevant_removed}")


def main():
    provider = OllamaProvider(
        host=settings.ollama_host,
        model=settings.ollama_model,
        timeout=settings.ollama_timeout,
    )

    gateway = LLMGateway(provider)

    understanding_service = QueryUnderstandingService(
        gateway
    )

    guardrails = ExpansionGuardrails()

    records = []

    for query in QUERIES:
        print("\n" + "=" * 70)
        print(f"QUERY: {query}")
        print("=" * 70)

        total_start = perf_counter()

        start = perf_counter()
        understanding = understanding_service.understand(query)
        understanding_ms = elapsed_ms(start)

        start = perf_counter()
        candidates = retrieve_candidates(query)
        retrieval_ms = elapsed_ms(start)

        start = perf_counter()
        selected = select_candidates(
            gateway, understanding, candidates
        )
        expansion_ms = elapsed_ms(start)

        start = perf_counter()
        validated = guardrails.validate(
            understanding, selected
        )
        guardrail_ms = elapsed_ms(start)

        total_ms = elapsed_ms(total_start)

        # Label before displaying selection decisions
        relevant_ids = label_candidates(candidates)

        print(f"\nIntent: {understanding.intent.value}")

        print("\nLLM SELECTIONS")

        for candidate in selected:
            reasons = guardrails.rejection_reasons(
                understanding, candidate
            )

            status = (
                f"REJECTED: {', '.join(reasons)}"
                if reasons
                else "ACCEPTED"
            )

            print(f"{candidate.title} | {status}")

        print("\nVALIDATED ALTERNATIVES")

        for candidate in validated:
            print(candidate.title)

        record = {
            "query": query,
            "understanding_ms": understanding_ms,
            "retrieval_ms": retrieval_ms,
            "expansion_ms": expansion_ms,
            "guardrail_ms": guardrail_ms,
            "total_ms": total_ms,
        }

        for stage, products in (
            ("retrieved", candidates),
            ("selected", selected),
            ("validated", validated),
        ):
            record[f"{stage}_count"] = len(products)

            record[f"{stage}_relevant"] = relevant_count(
                products, relevant_ids
            )

            record[f"{stage}_precision"] = precision(
                products, relevant_ids
            )

        records.append(record)

        print("\nQUERY METRICS")
        print(json.dumps(record, indent=2))

    print_summary(records)


if __name__ == "__main__":
    main()