from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    CONTENT_TYPE_LATEST,
    generate_latest,
)

from starlette.responses import Response


class HttpMetrics:

    def __init__(self):

        self.registry = CollectorRegistry()

        # Total requests grouped by endpoint and status.
        self.requests_total = Counter(
            "smartsearch_http_requests_total",
            "Total HTTP requests",
            labelnames=[
                "method",
                "route",
                "status_code",
            ],
            registry=self.registry,
        )

        # Request duration distribution in seconds.
        self.request_duration = Histogram(
            "smartsearch_http_request_duration_seconds",
            "HTTP request duration in seconds",
            labelnames=[
                "method",
                "route",
            ],
            buckets=(
                0.005,
                0.01,
                0.025,
                0.05,
                0.1,
                0.25,
                0.5,
                1.0,
                2.5,
                5.0,
                10.0,
                30.0,
                60.0,
            ),
            registry=self.registry,
        )

        # Number of requests currently being processed.
        self.requests_in_progress = Gauge(
            "smartsearch_http_requests_in_progress",
            "HTTP requests currently being processed",
            registry=self.registry,
        )

    def response(self) -> Response:

        return Response(
            content=generate_latest(self.registry),
            headers={
                "Content-Type": CONTENT_TYPE_LATEST,
            },
        )