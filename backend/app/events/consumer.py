import logging

from confluent_kafka import Consumer, KafkaException
from pydantic import ValidationError

from backend.app.models.events import SearchEvent
from backend.app.storage.search_event_repository import (
    SearchEventRepository,
)
from backend.app.events.reliability import persist_with_retry
from backend.app.events.consumer_metrics import ConsumerMetrics


logger = logging.getLogger(__name__)


class SearchEventConsumer:

    def __init__(
        self,
        bootstrap_servers: str = "127.0.0.1:9092",
        topic: str = "search.events",
        group_id: str = "smartsearch-analytics-v1",
        repository=None,
        consumer=None,
        metrics: ConsumerMetrics | None = None,
        max_attempts: int = 3,
        retry_delay: float = 0.25,
    ):
        self.topic = topic
        self.metrics = metrics
        self.max_attempts = max_attempts
        self.retry_delay = retry_delay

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

    def _process_message(self, message) -> str:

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
        inserted = persist_with_retry(
        operation=lambda: self.repository.save(event),
        max_attempts=self.max_attempts,
        initial_delay=self.retry_delay,
        on_retry=(
            self.metrics.record_retry
            if self.metrics is not None
            else None
        ),
    )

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

    def process_message(self, message) -> str:

        if self.metrics is None:
            return self._process_message(message)

        return self.metrics.observe(
            lambda: self._process_message(message)
        )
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

            self._process_message(message)

    def close(self):
        self._consumer.close()