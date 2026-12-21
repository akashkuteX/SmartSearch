import json
import logging

from confluent_kafka import Consumer, KafkaException
from psycopg.errors import ForeignKeyViolation
from pydantic import ValidationError

from backend.app.models.interaction import InteractionEvent
from backend.app.storage.interaction_repository import (
    InteractionRepository,
)
from backend.app.events.reliability import persist_with_retry
from backend.app.events.consumer_metrics import ConsumerMetrics


logger = logging.getLogger(__name__)


REQUIRED_FIELDS = {
    "event_id",
    "schema_version",
    "user_id",
    "product_id",
    "event_type",
    "occurred_at",
}


class InteractionEventConsumer:

    def __init__(
        self,
        bootstrap_servers: str = "127.0.0.1:9092",
        topic: str = "user.events",
        group_id: str = "smartsearch-interactions-v1",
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
            else InteractionRepository()
        )

        self.consumer = (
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

        # Commit only the processed message offset.
        partitions = self.consumer.commit(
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
            payload = json.loads(message.value())

            # Reject incomplete events instead of
            # generating new event identifiers.
            if not isinstance(payload, dict):
                raise ValueError("Expected an event object")

            if not REQUIRED_FIELDS.issubset(payload):
                raise ValueError(
                    "Missing required event fields"
                )

            event = InteractionEvent.model_validate(
                payload
            )

        except (ValidationError, ValueError, TypeError):

            logger.warning(
                "Invalid interaction: partition=%s offset=%s",
                message.partition(),
                message.offset(),
            )

            # Acknowledge permanently invalid messages
            # to prevent blocking the partition.
            self.commit(message)

            return "invalid"

        try:

            # Retry transient database failures with
            # bounded exponential backoff.
            inserted = persist_with_retry(
                operation=lambda: self.repository.save(
                    event
                ),
                max_attempts=self.max_attempts,
                initial_delay=self.retry_delay,
                on_retry=(
                    self.metrics.record_retry
                    if self.metrics is not None
                    else None
                ),
            )

        except ForeignKeyViolation:

            logger.warning(
                "Interaction references an unknown product: %s",
                event.event_id,
            )

            self.commit(message)

            return "invalid_product"

        # Commit only after successful persistence.
        # Exhausted retries propagate without committing.
        self.commit(message)

        status = "inserted" if inserted else "duplicate"

        logger.info(
            "Interaction %s: event_id=%s",
            status,
            event.event_id,
        )

        return status

    def process_message(self, message) -> str:

        # Preserve compatibility with consumers and
        # tests that do not configure metrics.
        if self.metrics is None:
            return self._process_message(message)

        return self.metrics.observe(
            lambda: self._process_message(message)
        )

    def run(self):

        self.consumer.subscribe([self.topic])

        logger.info(
            "Interaction consumer started: %s",
            self.topic,
        )

        while True:

            message = self.consumer.poll(1.0)

            if message is None:
                continue

            self.process_message(message)

    def close(self):

        self.consumer.close()