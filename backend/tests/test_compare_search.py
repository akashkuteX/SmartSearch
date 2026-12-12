from backend.app.evaluation.compare_search import (
    summarize,
)


def test_request_count():

    result = summarize([10, 20, 30])

    assert result["requests"] == 3


def test_mean_latency():

    result = summarize([10, 20, 30])

    assert result["mean_ms"] == 20


def test_median_latency():

    result = summarize([10, 20, 30, 40])

    assert result["p50_ms"] == 25


def test_percentile_order():

    result = summarize(
        list(range(1, 101))
    )

    assert (
        result["p50_ms"]
        <= result["p95_ms"]
        <= result["p99_ms"]
    )


def test_sequential_throughput():

    result = summarize([100, 100, 100])

    assert result["sequential_rps"] == 10