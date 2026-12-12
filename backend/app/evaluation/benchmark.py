import json
import statistics

from time import perf_counter
from urllib.parse import urlencode
from urllib.request import urlopen


BASE_URL = "http://127.0.0.1:8001/v1/search"

QUERIES = [
    "wireless headphones",
    "usb cable",
    "bluetooth speaker",
    "gaming mouse",
    "phone charger",
    "smart watch",
    "keyboard",
    "laptop stand",
    "power bank",
    "earphones",
]


def execute_search(query: str) -> tuple[float, int]:
    params = urlencode({
        "q": query,
        "page_size": 10,
    })

    start = perf_counter()

    with urlopen(f"{BASE_URL}?{params}", timeout=30) as response:
        result = json.loads(response.read())

    elapsed = (perf_counter() - start) * 1000

    return elapsed, result["took_ms"]


def benchmark(iterations: int = 10):
    api_latencies = []
    engine_latencies = []

    # Warm up the search engine
    for query in QUERIES:
        execute_search(query)

    start = perf_counter()

    for _ in range(iterations):
        for query in QUERIES:
            api_ms, engine_ms = execute_search(query)

            api_latencies.append(api_ms)
            engine_latencies.append(engine_ms)

    duration = perf_counter() - start

    percentiles = statistics.quantiles(
        api_latencies,
        n=100,
        method="inclusive",
    )

    return {
        "requests": len(api_latencies),
        "mean_api_ms": round(
            statistics.mean(api_latencies), 2
        ),
        "p50_api_ms": round(
            statistics.median(api_latencies), 2
        ),
        "p95_api_ms": round(percentiles[94], 2),
        "p99_api_ms": round(percentiles[98], 2),
        "mean_opensearch_ms": round(
            statistics.mean(engine_latencies), 2
        ),
        "sequential_requests_per_second": round(
            len(api_latencies) / duration, 2
        ),
    }


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))