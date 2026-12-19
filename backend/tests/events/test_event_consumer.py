from unittest.mock import Mock

import pytest
from confluent_kafka import KafkaException

from backend.app.events.consumer import SearchEventConsumer
from backend.app.models.events import SearchEvent


@pytest.fixture
def consumer():
    client = Mock()
    repository = Mock()

    client.commit.return_value = []
    repository.save.return_value = True

    service = SearchEventConsumer(
        repository=repository,
        consumer=client,
    )

    return service, client, repository


@pytest.fixture
def event():
    return SearchEvent(
        query="wireless headphones",
        strategy="hybrid",
        result_count=20,
        latency_ms=150,
    )


@pytest.fixture
def message(event):
    msg = Mock()

    msg.error.return_value = None
    msg.value.return_value = event.model_dump_json().encode()
    msg.partition.return_value = 0
    msg.offset.return_value = 10

    return msg


def test_valid_event(consumer, message, event):
    service, client, repository = consumer

    assert service.process_message(message) == "inserted"

    repository.save.assert_called_once_with(event)

    client.commit.assert_called_once_with(
        message=message,
        asynchronous=False,
    )


def test_duplicate_event(consumer, message):
    service, client, repository = consumer

    repository.save.return_value = False

    assert service.process_message(message) == "duplicate"

    repository.save.assert_called_once()
    client.commit.assert_called_once()


def test_persistence_before_commit(consumer, message):
    service, client, repository = consumer

    operations = []

    def save(event):
        operations.append("persist")
        return True

    def commit(**kwargs):
        operations.append("commit")
        return []

    repository.save.side_effect = save
    client.commit.side_effect = commit

    service.process_message(message)

    assert operations == ["persist", "commit"]


def test_database_failure(consumer, message):
    service, client, repository = consumer

    repository.save.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(RuntimeError):
        service.process_message(message)

    client.commit.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        b"invalid-json",
        b'{"type":"smoke_test"}',
        b"{}",
        b"null",
        b"",
        None,
    ],
)
def test_invalid_event(consumer, message, payload):
    service, client, repository = consumer

    message.value.return_value = payload

    assert service.process_message(message) == "invalid"

    repository.save.assert_not_called()
    client.commit.assert_called_once()


def test_empty_query(consumer, message, event):
    service, client, repository = consumer

    event.query = "   "
    message.value.return_value = event.model_dump_json().encode()

    assert service.process_message(message) == "invalid"

    repository.save.assert_not_called()
    client.commit.assert_called_once()


def test_commit_failure(consumer, message):
    service, client, repository = consumer

    client.commit.side_effect = KafkaException(
        "Offset commit failed"
    )

    with pytest.raises(KafkaException):
        service.process_message(message)

    repository.save.assert_called_once()


def test_partition_commit_error(consumer, message):
    service, client, repository = consumer

    partition = Mock()
    partition.error = "Commit failed"

    client.commit.return_value = [partition]

    with pytest.raises(KafkaException):
        service.process_message(message)

    repository.save.assert_called_once()


def test_kafka_message_error(consumer, message):
    service, client, repository = consumer

    message.error.return_value = "Kafka error"

    with pytest.raises(KafkaException):
        service.process_message(message)

    repository.save.assert_not_called()
    client.commit.assert_not_called()


def test_consumer_close(consumer):
    service, client, _ = consumer

    service.close()

    client.close.assert_called_once()


def test_consumer_subscription(consumer):
    service, client, _ = consumer

    client.poll.side_effect = KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        service.run()

    client.subscribe.assert_called_once_with(
        ["search.events"]
    )


def test_consumer_stops_on_database_failure(
    consumer,
    message,
):
    service, client, repository = consumer

    client.poll.return_value = message

    repository.save.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(RuntimeError):
        service.run()

    client.poll.assert_called_once_with(1.0)
    client.commit.assert_not_called()