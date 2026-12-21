from contextvars import ContextVar

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    CONTENT_TYPE_LATEST,
    generate_latest,
)

from starlette.responses import Response


LATENCY_BUCKETS = (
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
)


class HttpMetrics:

    def __init__(self):

        self.registry = CollectorRegistry()

        # HTTP metrics
        self.requests_total = Counter(
            "smartsearch_http_requests_total",
            "Total HTTP requests",
            ["method", "route", "status_code"],
            registry=self.registry,
        )

        self.request_duration = Histogram(
            "smartsearch_http_request_duration_seconds",
            "HTTP request duration in seconds",
            ["method", "route"],
            buckets=LATENCY_BUCKETS,
            registry=self.registry,
        )

        self.requests_in_progress = Gauge(
            "smartsearch_http_requests_in_progress",
            "HTTP requests currently being processed",
            registry=self.registry,
        )

        # Search metrics
        self.search_requests_total = Counter(
            "smartsearch_search_requests_total",
            "Total search handler invocations",
            ["mode"],
            registry=self.registry,
        )

        self.search_duration = Histogram(
            "smartsearch_search_duration_seconds",
            "Search handler execution duration in seconds",
            ["mode"],
            buckets=LATENCY_BUCKETS,
            registry=self.registry,
        )

        self.search_degraded_total = Counter(
            "smartsearch_search_degraded_total",
            "Total degraded search responses",
            ["mode"],
            registry=self.registry,
        )

        # Enrichment cache metrics
        self.cache_lookups_total = Counter(
            "smartsearch_cache_lookups_total",
            "Total query enrichment cache lookups",
            ["tier", "outcome"],
            registry=self.registry,
        )

        # Recommendation metrics
        self.recommendation_requests_total = Counter(
            "smartsearch_recommendation_requests_total",
            "Total recommendation handler invocations",
            ["strategy"],
            registry=self.registry,
        )

        self.recommendation_duration = Histogram(
            "smartsearch_recommendation_duration_seconds",
            "Recommendation handler duration in seconds",
            ["strategy"],
            buckets=LATENCY_BUCKETS,
            registry=self.registry,
        )

        self.recommendation_degraded_total = Counter(
            "smartsearch_recommendation_degraded_total",
            "Total degraded recommendation responses",
            ["strategy"],
            registry=self.registry,
        )

        self.recommendation_results_total = Counter(
            "smartsearch_recommendation_results_total",
            "Recommendation responses by requested and served strategy",
            ["requested_strategy", "served_strategy"],
            registry=self.registry,
        )

                # Kafka producer metrics
        self.kafka_submission_total = Counter(
            "smartsearch_kafka_submission_total",
            "Kafka event queue submission outcomes",
            ["producer", "outcome"],
            registry=self.registry,
        )

        self.kafka_delivery_total = Counter(
            "smartsearch_kafka_delivery_total",
            "Kafka event delivery callback outcomes",
            ["producer", "outcome"],
            registry=self.registry,
        )

        self.kafka_poll_errors_total = Counter(
            "smartsearch_kafka_poll_errors_total",
            "Kafka producer polling errors",
            ["producer"],
            registry=self.registry,
        )

                # LLM execution metrics
        self.llm_requests_total = Counter(
            "smartsearch_llm_requests_total",
            "Total structured LLM generation attempts",
            ["outcome"],
            registry=self.registry,
        )

        self.llm_duration = Histogram(
            "smartsearch_llm_duration_seconds",
            "Structured LLM generation duration in seconds",
            ["outcome"],
            buckets=LATENCY_BUCKETS,
            registry=self.registry,
        )

        self.llm_fallback_total = Counter(
            "smartsearch_llm_fallback_total",
            "Total LLM fallback invocations",
            ["operation"],
            registry=self.registry,
        )

    def response(self) -> Response:

        return Response(
            content=generate_latest(self.registry),
            headers={
                "Content-Type": CONTENT_TYPE_LATEST,
            },
        )


# Makes the application metrics available to request handlers.
current_http_metrics: ContextVar[HttpMetrics | None] = (
    ContextVar(
        "current_http_metrics",
        default=None,
    )
)


def get_http_metrics() -> HttpMetrics | None:
    return current_http_metrics.get()