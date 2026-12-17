from unittest.mock import Mock

import pytest
from confluent_kafka import KafkaException

from backend.app.events.producer import SearchEventProducer
from backend.app.models.events import SearchEvent


@pytest.fixture
def producer():
    client = Mock()
    service = SearchEventProducer(producer=client)

    return service, client


@pytest.fixture
def event():
    return SearchEvent(
        query="Wireless Headphones",
        strategy="hybrid",
        enriched=True,
        result_count=20,
        latency_ms=162.25,
        cache_tier="l1",
    )


def test_publish_success(producer, event):
    service, client = producer

    assert service.publish(event) is True

    client.produce.assert_called_once()
    client.poll.assert_called_once_with(0)


def test_publish_topic(producer, event):
    service, client = producer

    service.publish(event)

    kwargs = client.produce.call_args.kwargs

    assert kwargs["topic"] == "search.events"


def test_partition_key_normalization(producer, event):
    service, client = producer

    event.query = "  WIRELESS   Headphones  "

    service.publish(event)

    kwargs = client.produce.call_args.kwargs

    assert kwargs["key"] == b"wireless headphones"


def test_event_payload(producer, event):
    service, client = producer

    service.publish(event)

    payload = client.produce.call_args.kwargs["value"]

    restored = SearchEvent.model_validate_json(payload)

    assert restored == event


def test_custom_topic(event):
    client = Mock()

    service = SearchEventProducer(
        topic="test.events",
        producer=client,
    )

    service.publish(event)

    assert (
        client.produce.call_args.kwargs["topic"]
        == "test.events"
    )


def test_queue_full(producer, event):
    service, client = producer

    client.produce.side_effect = BufferError(
        "Queue full"
    )

    assert service.publish(event) is False


def test_kafka_failure(producer, event):
    service, client = producer

    client.produce.side_effect = KafkaException(
        "Broker unavailable"
    )

    assert service.publish(event) is False


def test_publish_does_not_flush(producer, event):
    service, client = producer

    service.publish(event)

    client.flush.assert_not_called()


def test_close_success(producer):
    service, client = producer

    client.flush.return_value = 0

    assert service.close() == 0

    client.flush.assert_called_once_with(5.0)


def test_close_with_pending_messages(producer):
    service, client = producer

    client.flush.return_value = 3

    assert service.close() == 3


def test_custom_close_timeout(producer):
    service, client = producer

    client.flush.return_value = 0

    service.close(timeout=2.0)

    client.flush.assert_called_once_with(2.0)


def test_delivery_callback_success(producer, caplog):
    service, _ = producer

    service._delivery_callback(None, Mock())

    assert "delivery failed" not in caplog.text


def test_delivery_callback_failure(producer, caplog):
    service, _ = producer

    service._delivery_callback(
        "Broker unavailable",
        Mock(),
    )

    assert "Search event delivery failed" in caplog.text