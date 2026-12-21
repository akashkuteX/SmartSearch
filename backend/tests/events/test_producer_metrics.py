from unittest.mock import Mock

import pytest

from backend.app.core.metrics import HttpMetrics
from backend.app.events.producer import SearchEventProducer
from backend.app.events.interaction_producer import (
    InteractionEventProducer,
)


@pytest.fixture(
    params=[
        (SearchEventProducer, "search"),
        (InteractionEventProducer, "interaction"),
    ]
)
def setup_producer(request):

    producer_class, name = request.param

    metrics = HttpMetrics()

    kafka_client = Mock()

    producer = producer_class(
        producer=kafka_client,
        metrics=metrics,
    )

    event = Mock()
    event.query = "Wireless Headphones"
    event.user_id = "test-user"
    event.model_dump_json.return_value = "{}"

    return producer, kafka_client, metrics, name, event


def test_successful_submission(setup_producer):

    producer, client, metrics, name, event = setup_producer

    assert producer.publish(event) is True

    total = metrics.registry.get_sample_value(
        "smartsearch_kafka_submission_total",
        {
            "producer": name,
            "outcome": "queued",
        },
    )

    assert total == 1


def test_submission_failure(setup_producer):

    producer, client, metrics, name, event = setup_producer

    client.produce.side_effect = BufferError()

    assert producer.publish(event) is False

    total = metrics.registry.get_sample_value(
        "smartsearch_kafka_submission_total",
        {
            "producer": name,
            "outcome": "failed",
        },
    )

    assert total == 1


def test_delivery_success(setup_producer):

    producer, client, metrics, name, event = setup_producer

    assert producer.publish(event) is True

    callback = client.produce.call_args.kwargs[
        "on_delivery"
    ]

    # Simulate acknowledgement from Kafka.
    callback(None, Mock())

    total = metrics.registry.get_sample_value(
        "smartsearch_kafka_delivery_total",
        {
            "producer": name,
            "outcome": "delivered",
        },
    )

    assert total == 1


def test_delivery_failure(setup_producer):

    producer, client, metrics, name, event = setup_producer

    assert producer.publish(event) is True

    callback = client.produce.call_args.kwargs[
        "on_delivery"
    ]

    # Simulate asynchronous delivery failure.
    callback(RuntimeError("Delivery failed"), Mock())

    total = metrics.registry.get_sample_value(
        "smartsearch_kafka_delivery_total",
        {
            "producer": name,
            "outcome": "failed",
        },
    )

    assert total == 1


def test_poll_failure(setup_producer):

    producer, client, metrics, name, event = setup_producer

    client.poll.side_effect = BufferError()

    assert producer.publish(event) is False

    queued = metrics.registry.get_sample_value(
        "smartsearch_kafka_submission_total",
        {
            "producer": name,
            "outcome": "queued",
        },
    )

    poll_errors = metrics.registry.get_sample_value(
        "smartsearch_kafka_poll_errors_total",
        {"producer": name},
    )

    assert queued == 1
    assert poll_errors == 1