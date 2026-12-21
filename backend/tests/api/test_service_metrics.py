import pytest

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from backend.app.core.metrics import HttpMetrics

from backend.app.core.service_metrics import (
    observe_search,
    observe_recommendation,
    record_cache_lookup,
)

from backend.app.middleware.prometheus import (
    PrometheusMiddleware,
)

from backend.app.models.cache import CacheTier


class TestResult(BaseModel):

    __test__ = False

    degraded: bool = False
    strategy: str = "personalized"


@pytest.fixture
def metrics():
    return HttpMetrics()


@pytest.fixture
def client(metrics):

    app = FastAPI()

    app.add_middleware(
        PrometheusMiddleware,
        metrics=metrics,
    )

    @app.get("/search")
    @observe_search
    def search(
        mode: str = "keyword",
        degraded: bool = False,
        fail: bool = False,
    ):

        if fail:
            raise HTTPException(status_code=503)

        return TestResult(degraded=degraded)

    @app.get("/recommendations")
    @observe_recommendation("personalized")
    def recommendations():

        return TestResult(
            strategy="popular",
            degraded=True,
        )

    @app.get("/cache")
    def cache():

        record_cache_lookup(CacheTier.L1)

        record_cache_lookup(CacheTier.L2)

        record_cache_lookup(CacheTier.SEMANTIC)

        record_cache_lookup()

        record_cache_lookup(failed=True)

        return {"status": "ok"}

    with TestClient(app) as test_client:
        yield test_client


def test_search_request_counter(client, metrics):

    client.get("/search?mode=hybrid")

    client.get("/search?mode=hybrid")

    total = metrics.registry.get_sample_value(
        "smartsearch_search_requests_total",
        {"mode": "hybrid"},
    )

    assert total == 2


def test_search_duration(client, metrics):

    client.get("/search?mode=keyword")

    count = metrics.registry.get_sample_value(
        "smartsearch_search_duration_seconds_count",
        {"mode": "keyword"},
    )

    assert count == 1


def test_search_degradation(client, metrics):

    client.get(
        "/search?mode=hybrid&degraded=true"
    )

    total = metrics.registry.get_sample_value(
        "smartsearch_search_degraded_total",
        {"mode": "hybrid"},
    )

    assert total == 1


def test_failed_search_is_measured(client, metrics):

    response = client.get(
        "/search?mode=semantic&fail=true"
    )

    assert response.status_code == 503

    count = metrics.registry.get_sample_value(
        "smartsearch_search_duration_seconds_count",
        {"mode": "semantic"},
    )

    assert count == 1


def test_cache_tier_hits(client, metrics):

    client.get("/cache")

    for tier in ("l1", "l2", "semantic"):

        total = metrics.registry.get_sample_value(
            "smartsearch_cache_lookups_total",
            {
                "tier": tier,
                "outcome": "hit",
            },
        )

        assert total == 1


def test_cache_miss_and_error(client, metrics):

    client.get("/cache")

    for outcome in ("miss", "error"):

        total = metrics.registry.get_sample_value(
            "smartsearch_cache_lookups_total",
            {
                "tier": "none",
                "outcome": outcome,
            },
        )

        assert total == 1


def test_recommendation_metrics(client, metrics):

    client.get("/recommendations")

    total = metrics.registry.get_sample_value(
        "smartsearch_recommendation_requests_total",
        {"strategy": "personalized"},
    )

    count = metrics.registry.get_sample_value(
        "smartsearch_recommendation_duration_seconds_count",
        {"strategy": "personalized"},
    )

    assert total == 1
    assert count == 1


def test_recommendation_fallback(client, metrics):

    client.get("/recommendations")

    total = metrics.registry.get_sample_value(
        "smartsearch_recommendation_results_total",
        {
            "requested_strategy": "personalized",
            "served_strategy": "popular",
        },
    )

    assert total == 1


def test_recommendation_degradation(client, metrics):

    client.get("/recommendations")

    total = metrics.registry.get_sample_value(
        "smartsearch_recommendation_degraded_total",
        {"strategy": "personalized"},
    )

    assert total == 1


def test_decorator_without_metrics():

    @observe_search
    def search(mode="keyword"):
        return "success"

    assert search() == "success"