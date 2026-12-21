from time import perf_counter
from typing import Callable

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Histogram,
)


class ConsumerMetrics:

    def __init__(self, worker: str):

        self.worker = worker
        self.registry = CollectorRegistry()

        self.events = Counter(
            "smartsearch_kafka_consumer_events",
            "Kafka consumer processing outcomes",
            ["worker", "outcome"],
            registry=self.registry,
        )

        self.retries = Counter(
            "smartsearch_kafka_consumer_retries",
            "Transient consumer persistence retries",
            ["worker"],
            registry=self.registry,
        )

        self.duration = Histogram(
            "smartsearch_kafka_consumer_duration_seconds",
            "Kafka event processing duration",
            ["worker", "outcome"],
            registry=self.registry,
        )

        self.retries.labels(worker=self.worker)

        outcomes = (
            "inserted",
            "duplicate",
            "invalid",
            "invalid_product",
            "error",
        )

        for outcome in outcomes:

            self.events.labels(
                worker=self.worker,
                outcome=outcome,
            )

            self.duration.labels(
                worker=self.worker,
                outcome=outcome,
            )

    def record_retry(self) -> None:

        self.retries.labels(
            worker=self.worker,
        ).inc()

    def observe(
        self,
        operation: Callable[[], str],
    ) -> str:

        started_at = perf_counter()
        outcome = "error"

        try:
            outcome = operation()

            return outcome

        finally:

            self.events.labels(
                worker=self.worker,
                outcome=outcome,
            ).inc()

            self.duration.labels(
                worker=self.worker,
                outcome=outcome,
            ).observe(
                perf_counter() - started_at
            )