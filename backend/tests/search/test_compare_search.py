from backend.app.evaluation.compare_search import (
    summarize,
)

from unittest.mock import patch

from backend.app.evaluation import compare_search


def test_all_search_modes():

    assert set(compare_search.MODES) == {
        "keyword",
        "semantic",
        "hybrid",
    }


def test_benchmark_all_modes():

    def mock_search(query, mode):

        return {
            "mode": mode,
            "degraded": False,
        }, 10.0

    with patch.object(
        compare_search,
        "execute_search",
        side_effect=mock_search,
    ), patch.object(
        compare_search,
        "QUERIES",
        ["headphones", "charger"],
    ), patch.object(
        compare_search,
        "ITERATIONS",
        2,
    ):

        results = compare_search.benchmark()

    assert len(results) == 3

    for mode in compare_search.MODES:

        assert results[mode]["requests"] == 4
        assert results[mode]["mean_ms"] == 10.0


def test_reject_degraded_response():

    import pytest

    def mock_search(query, mode):

        return {
            "mode": mode,
            "degraded": True,
        }, 10.0

    with patch.object(
        compare_search,
        "execute_search",
        side_effect=mock_search,
    ), patch.object(
        compare_search,
        "QUERIES",
        ["headphones"],
    ), patch.object(
        compare_search,
        "ITERATIONS",
        1,
    ):

        with pytest.raises(
            RuntimeError,
            match="Degraded response",
        ):

            compare_search.benchmark()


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