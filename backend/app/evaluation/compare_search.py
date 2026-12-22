import json
import statistics

from time import perf_counter
from urllib.parse import urlencode
from urllib.request import urlopen
from time import perf_counter, sleep


BASE_URL = "http://127.0.0.1:8001/v1/search"

MODES = ["keyword", "semantic", "hybrid"]

ITERATIONS = 10

QUERIES = [
    "wireless headphones",
    "USB Type C cable",
    "gaming mouse",
    "bluetooth speaker",
    "power bank",
    "something to charge my phone while travelling",
    "listen to music without disturbing others",
    "device to connect my laptop to a monitor",
    "something to protect my phone from scratches",
    "accessories for working comfortably on a computer",
]


def execute_search(query: str, mode: str):
    params = urlencode({
        "q": query,
        "mode": mode,
        "page_size": 5,
        "enrich": "false",
    })

    # Respect the API rate limit.
    sleep(0.15)

    # Exclude pacing delay from response latency.
    start = perf_counter()

    with urlopen(
        f"{BASE_URL}?{params}",
        timeout=30,
    ) as response:
        result = json.load(response)

    elapsed = (perf_counter() - start) * 1000

    return result, elapsed

def summarize(latencies: list[float]) -> dict:

    percentiles = statistics.quantiles(
        latencies,
        n=100,
        method="inclusive",
    )

    return {
        "requests": len(latencies),
        "mean_ms": round(statistics.mean(latencies), 2),
        "p50_ms": round(statistics.median(latencies), 2),
        "p95_ms": round(percentiles[94], 2),
        "p99_ms": round(percentiles[98], 2),
        "min_ms": round(min(latencies), 2),
        "max_ms": round(max(latencies), 2),
        "sequential_rps": round(
            len(latencies) / (sum(latencies) / 1000),
            2,
        ),
    }


def benchmark():

    measurements = {
        mode: [] for mode in MODES
    }

    # Warm up all retrieval modes
    for query in QUERIES:
        for mode in MODES:
            execute_search(query, mode)

    print("Warm-up completed")

    for iteration in range(ITERATIONS):

        for index, query in enumerate(QUERIES):

            # Rotate execution order to reduce bias
            offset = (iteration + index) % len(MODES)

            modes = MODES[offset:] + MODES[:offset]

            for mode in modes:

                result, elapsed = execute_search(
                    query, mode
                )

                # Reject degraded benchmark responses
                if result.get("degraded"):
                    raise RuntimeError(
                        f"Degraded response: {mode}"
                    )

                if result.get("mode") != mode:
                    raise RuntimeError(
                        f"Requested mode: {mode}, "
                        f"returned mode: {result.get('mode')}, "
                        f"query: {query}"
                    )

                measurements[mode].append(elapsed)

        print(
            f"Iteration {iteration + 1}/{ITERATIONS}"
        )

    return {
        mode: summarize(latencies)
        for mode, latencies in measurements.items()
    }


if __name__ == "__main__":

    results = benchmark()

    print("\nBenchmark results:")

    print(json.dumps(results, indent=2))