import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.core.metrics import HttpMetrics

from backend.app.middleware.prometheus import (
    PrometheusMiddleware,
)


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

    app.add_api_route(
        "/metrics",
        metrics.response,
        methods=["GET"],
    )

    @app.get("/test")
    def test_endpoint():
        return {"status": "ok"}

    @app.get("/products/{product_id}")
    def product_endpoint(product_id: str):
        return {"product_id": product_id}

    @app.get("/failure")
    def failed_endpoint():
        raise RuntimeError("Test failure")

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as test_client:
        yield test_client


def test_request_counter(client, metrics):

    client.get("/test")
    client.get("/test")

    total = metrics.registry.get_sample_value(
        "smartsearch_http_requests_total",
        {
            "method": "GET",
            "route": "/test",
            "status_code": "200",
        },
    )

    assert total == 2


def test_request_duration(client, metrics):

    client.get("/test")

    count = metrics.registry.get_sample_value(
        "smartsearch_http_request_duration_seconds_count",
        {
            "method": "GET",
            "route": "/test",
        },
    )

    assert count == 1


def test_route_cardinality(client, metrics):

    client.get("/products/product-1")
    client.get("/products/product-2")

    total = metrics.registry.get_sample_value(
        "smartsearch_http_requests_total",
        {
            "method": "GET",
            "route": "/products/{product_id}",
            "status_code": "200",
        },
    )

    assert total == 2


def test_failed_request_recorded(client, metrics):

    response = client.get("/failure")

    assert response.status_code == 500

    total = metrics.registry.get_sample_value(
        "smartsearch_http_requests_total",
        {
            "method": "GET",
            "route": "/failure",
            "status_code": "500",
        },
    )

    assert total == 1


def test_in_progress_reset(client, metrics):

    client.get("/test")
    client.get("/failure")

    active = metrics.registry.get_sample_value(
        "smartsearch_http_requests_in_progress"
    )

    assert active == 0


def test_metrics_endpoint(client):

    client.get("/test")

    response = client.get("/metrics")

    assert response.status_code == 200

    assert (
        "smartsearch_http_requests_total"
        in response.text
    )

    assert (
        "smartsearch_http_request_duration_seconds"
        in response.text
    )


def test_metrics_scrape_excluded(client, metrics):

    client.get("/metrics")

    total = metrics.registry.get_sample_value(
        "smartsearch_http_requests_total",
        {
            "method": "GET",
            "route": "/metrics",
            "status_code": "200",
        },
    )

    assert total is None


def test_unmatched_routes_bounded(client, metrics):

    client.get("/missing-1")
    client.get("/missing-2")

    total = metrics.registry.get_sample_value(
        "smartsearch_http_requests_total",
        {
            "method": "GET",
            "route": "<unmatched>",
            "status_code": "404",
        },
    )

    assert total == 2