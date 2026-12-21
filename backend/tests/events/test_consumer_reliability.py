from unittest.mock import Mock

import pytest

from psycopg import OperationalError
from prometheus_client import generate_latest

from backend.app.events.reliability import persist_with_retry
from backend.app.events.consumer_metrics import ConsumerMetrics


def test_success_does_not_retry():

    operation = Mock(return_value=True)
    sleeper = Mock()

    assert persist_with_retry(
        operation,
        sleeper=sleeper,
    ) is True

    operation.assert_called_once()
    sleeper.assert_not_called()


def test_transient_failure_retries_successfully():

    operation = Mock(
        side_effect=[
            OperationalError("Database unavailable"),
            True,
        ]
    )

    sleeper = Mock()

    assert persist_with_retry(
        operation,
        sleeper=sleeper,
    ) is True

    assert operation.call_count == 2

    sleeper.assert_called_once_with(0.25)


def test_retries_use_exponential_backoff():

    operation = Mock(
        side_effect=[
            OperationalError("Failure"),
            OperationalError("Failure"),
            True,
        ]
    )

    delays = []

    assert persist_with_retry(
        operation,
        sleeper=delays.append,
    ) is True

    assert delays == [0.25, 0.5]


def test_retry_exhaustion_raises_error():

    operation = Mock(
        side_effect=OperationalError("Database unavailable")
    )

    with pytest.raises(OperationalError):

        persist_with_retry(
            operation,
            max_attempts=3,
            sleeper=Mock(),
        )

    assert operation.call_count == 3


def test_permanent_failure_is_not_retried():

    operation = Mock(
        side_effect=ValueError("Invalid event")
    )

    with pytest.raises(ValueError):

        persist_with_retry(
            operation,
            sleeper=Mock(),
        )

    operation.assert_called_once()


def test_worker_metrics_record_success():

    metrics = ConsumerMetrics(worker="search")

    assert metrics.observe(
        lambda: "inserted"
    ) == "inserted"

    output = generate_latest(
        metrics.registry
    ).decode()

    assert (
        'smartsearch_kafka_consumer_events_total'
        '{outcome="inserted",worker="search"} 1.0'
    ) in output


def test_worker_metrics_record_retries():

    metrics = ConsumerMetrics(worker="interaction")

    metrics.record_retry()

    output = generate_latest(
        metrics.registry
    ).decode()

    assert (
        'smartsearch_kafka_consumer_retries_total'
        '{worker="interaction"} 1.0'
    ) in output


def test_worker_metrics_record_failure():

    metrics = ConsumerMetrics(worker="search")

    operation = Mock(
        side_effect=RuntimeError("Processing failed")
    )

    with pytest.raises(RuntimeError):
        metrics.observe(operation)

    output = generate_latest(
        metrics.registry
    ).decode()

    assert (
        'smartsearch_kafka_consumer_events_total'
        '{outcome="error",worker="search"} 1.0'
    ) in output