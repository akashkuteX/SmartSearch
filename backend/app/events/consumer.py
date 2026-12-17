import logging

from confluent_kafka import Consumer, KafkaException
from pydantic import ValidationError

from backend.app.models.events import SearchEvent
from backend.app.storage.search_event_repository import (
    SearchEventRepository,
)


logger = logging.getLogger(__name__)


class SearchEventConsumer:

    def __init__(
        self,
        bootstrap_servers: str = "127.0.0.1:9092",
        topic: str = "search.events",
        group_id: str = "smartsearch-analytics-v1",
        repository=None,
        consumer=None,
    ):
        self.topic = topic

        self.repository = (
            repository
            if repository is not None
            else SearchEventRepository()
        )

        self._consumer = (
            consumer
            if consumer is not None
            else Consumer({
                "bootstrap.servers": bootstrap_servers,
                "group.id": group_id,
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,
                "enable.auto.offset.store": False,
                "max.poll.interval.ms": 300000,
            })
        )

    def commit(self, message):
        # Commit only the processed message offset
        partitions = self._consumer.commit(
            message=message,
            asynchronous=False,
        )

        for partition in partitions or []:
            if partition.error is not None:
                raise KafkaException(partition.error)

    def process_message(self, message) -> str:

        if message.error():
            raise KafkaException(message.error())

        try:
            # Validate the event contract
            event = SearchEvent.model_validate_json(
                message.value()
            )

            if not event.query.strip():
                raise ValueError("Empty search query")

        except (ValidationError, ValueError):
            logger.warning(
                "Skipping invalid event: partition=%s offset=%s",
                message.partition(),
                message.offset(),
            )

            self.commit(message)

            return "invalid"

        # Persist before acknowledging Kafka
        inserted = self.repository.save(event)

        self.commit(message)

        if inserted:
            logger.info(
                "Persisted event: %s",
                event.event_id,
            )

            return "inserted"

        logger.info(
            "Duplicate event ignored: %s",
            event.event_id,
        )

        return "duplicate"

    def run(self):

        self._consumer.subscribe([self.topic])

        logger.info(
            "Consuming events from %s",
            self.topic,
        )

        while True:
            message = self._consumer.poll(1.0)

            if message is None:
                continue

            self.process_message(message)

    def close(self):
        self._consumer.close()