import json
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from psycopg.errors import ForeignKeyViolation

from backend.app.models.interaction import InteractionEvent
from backend.app.events.interaction_producer import (
    InteractionEventProducer,
)
from backend.app.events.interaction_consumer import (
    InteractionEventConsumer,
)
from backend.app.storage.interaction_repository import (
    InteractionRepository,
)


@pytest.fixture
def event():
    return InteractionEvent(
        user_id="test-user",
        product_id=uuid4(),
        event_type="click",
    )


@pytest.fixture
def producer():
    return MagicMock()


@pytest.fixture
def repository():
    return MagicMock()


@pytest.fixture
def consumer():
    return MagicMock()


@pytest.fixture
def handler(repository, consumer):
    return InteractionEventConsumer(
        repository=repository,
        consumer=consumer,
    )


def make_message(payload):
    message = MagicMock()
    message.error.return_value = None
    message.value.return_value = payload
    message.partition.return_value = 0
    message.offset.return_value = 10

    return message


# Producer tests

def test_publish_success(event, producer):
    service = InteractionEventProducer(producer=producer)

    assert service.publish(event) is True
    producer.produce.assert_called_once()
    producer.poll.assert_called_once_with(0)


def test_user_partition_key(event, producer):
    service = InteractionEventProducer(producer=producer)
    service.publish(event)

    kwargs = producer.produce.call_args.kwargs

    assert kwargs["key"] == b"test-user"
    assert kwargs["topic"] == "user.events"


def test_serialized_payload(event, producer):
    service = InteractionEventProducer(producer=producer)
    service.publish(event)

    payload = producer.produce.call_args.kwargs["value"]

    assert InteractionEvent.model_validate_json(payload) == event


def test_producer_queue_full(event, producer):
    producer.produce.side_effect = BufferError()

    service = InteractionEventProducer(producer=producer)

    assert service.publish(event) is False


def test_producer_flush(producer):
    producer.flush.return_value = 0

    service = InteractionEventProducer(producer=producer)

    assert service.close() == 0
    producer.flush.assert_called_once_with(5.0)


# Consumer tests

def test_insert_event(event, handler, repository, consumer):
    repository.save.return_value = True
    message = make_message(event.model_dump_json())

    assert handler.process_message(message) == "inserted"

    repository.save.assert_called_once_with(event)
    consumer.commit.assert_called_once_with(
        message=message,
        asynchronous=False,
    )


def test_duplicate_event(event, handler, repository, consumer):
    repository.save.return_value = False
    message = make_message(event.model_dump_json())

    assert handler.process_message(message) == "duplicate"
    consumer.commit.assert_called_once()


@pytest.mark.parametrize(
    "payload",
    [
        b"invalid-json",
        b"[]",
        b"null",
        b"{}",
        None,
    ],
)
def test_invalid_payload(payload, handler, repository, consumer):
    message = make_message(payload)

    assert handler.process_message(message) == "invalid"

    repository.save.assert_not_called()
    consumer.commit.assert_called_once()


@pytest.mark.parametrize(
    "field",
    [
        "event_id",
        "schema_version",
        "user_id",
        "product_id",
        "event_type",
        "occurred_at",
    ],
)
def test_missing_required_field(
    field, event, handler, repository, consumer
):
    payload = event.model_dump(mode="json")
    del payload[field]

    message = make_message(json.dumps(payload))

    assert handler.process_message(message) == "invalid"

    repository.save.assert_not_called()
    consumer.commit.assert_called_once()


def test_database_failure_does_not_commit(
    event, handler, repository, consumer
):
    repository.save.side_effect = RuntimeError(
        "Database unavailable"
    )

    message = make_message(event.model_dump_json())

    with pytest.raises(RuntimeError):
        handler.process_message(message)

    consumer.commit.assert_not_called()


def test_unknown_product(
    event, handler, repository, consumer
):
    repository.save.side_effect = ForeignKeyViolation()

    message = make_message(event.model_dump_json())

    assert handler.process_message(message) == "invalid_product"
    consumer.commit.assert_called_once()


def test_persistence_before_offset_commit(
    event, handler, repository, consumer
):
    operations = []

    def save(value):
        operations.append("save")
        return True

    def commit(**kwargs):
        operations.append("commit")
        return []

    repository.save.side_effect = save
    consumer.commit.side_effect = commit

    handler.process_message(
        make_message(event.model_dump_json())
    )

    assert operations == ["save", "commit"]


def test_consumer_close(handler, consumer):
    handler.close()
    consumer.close.assert_called_once()


# Repository tests

@pytest.mark.parametrize("inserted", [True, False])
def test_repository_save(event, inserted):
    with patch(
        "backend.app.storage.database.pool"
    ) as pool:
        conn = pool.connection.return_value.__enter__.return_value

        conn.execute.return_value.fetchone.return_value = (
            {"event_id": event.event_id}
            if inserted else None
        )

        repository = InteractionRepository()

        assert repository.save(event) is inserted

        query, params = conn.execute.call_args.args

        assert "ON CONFLICT (event_id) DO NOTHING" in query
        assert params[0] == event.event_id
        assert params[2] == event.user_id
        assert params[3] == event.product_id


@pytest.mark.parametrize("exists", [True, False])
def test_repository_exists(event, exists):
    with patch(
        "backend.app.storage.database.pool"
    ) as pool:
        conn = pool.connection.return_value.__enter__.return_value

        conn.execute.return_value.fetchone.return_value = (
            {"exists": 1} if exists else None
        )

        assert InteractionRepository().exists(
            event.event_id
        ) is exists


def test_repository_count():
    with patch(
        "backend.app.storage.database.pool"
    ) as pool:
        conn = pool.connection.return_value.__enter__.return_value

        conn.execute.return_value.fetchone.return_value = {
            "total": 5
        }

        assert InteractionRepository().count("test-user") == 5