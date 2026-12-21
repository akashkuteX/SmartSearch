import logging

from confluent_kafka import KafkaException, Producer

from backend.app.cache.key_builder import CacheKeyBuilder
from backend.app.models.events import SearchEvent
from backend.app.core.metrics import HttpMetrics


logger = logging.getLogger(__name__)


class SearchEventProducer:

    def __init__(
        self,
        bootstrap_servers: str = "127.0.0.1:9092",
        topic: str = "search.events",
        producer=None,
        metrics: HttpMetrics | None = None,
    ):
        self.topic = topic
        self.metrics = metrics

        self.key_builder = CacheKeyBuilder()

        self._producer = (
            producer if producer is not None else Producer({
                "bootstrap.servers": bootstrap_servers,
                "client.id": "smartsearch-api",
                "enable.idempotence": True,
                "acks": "all",
                "linger.ms": 5,
                "message.timeout.ms": 5000,
                "queue.buffering.max.messages": 10000,
            })
        )

    @staticmethod
    def _delivery_callback(error, message):

        if error is not None:
            logger.warning(
                "Search event delivery failed: %s",
                error,
            )

    def _observed_delivery_callback(self, error, message):

        if self.metrics is not None:

            self.metrics.kafka_delivery_total.labels(
                producer="search",
                outcome=(
                    "failed" if error is not None
                    else "delivered"
                ),
            ).inc()

        self._delivery_callback(error, message)

    def publish(self, event: SearchEvent) -> bool:

        queued = False

        try:

            key = self.key_builder.normalize_query(
                event.query
            )

            # Queue the event without waiting for Kafka.
            self._producer.produce(
                topic=self.topic,
                key=key.encode("utf-8"),
                value=event.model_dump_json().encode("utf-8"),
                on_delivery=self._observed_delivery_callback,
            )

            queued = True

            if self.metrics is not None:

                self.metrics.kafka_submission_total.labels(
                    producer="search",
                    outcome="queued",
                ).inc()

            # Process pending delivery callbacks.
            self._producer.poll(0)

            return True

        except (KafkaException, BufferError):

            if self.metrics is not None:

                if queued:

                    self.metrics.kafka_poll_errors_total.labels(
                        producer="search",
                    ).inc()

                else:

                    self.metrics.kafka_submission_total.labels(
                        producer="search",
                        outcome="failed",
                    ).inc()

            logger.warning(
                "Unable to publish search event",
                exc_info=True,
            )

            return False

    def close(self, timeout: float = 5.0) -> int:

        # Wait for pending messages during shutdown.
        return self._producer.flush(timeout)

    def check_health(self, timeout: float = 0.5) -> bool:

        metadata = self._producer.list_topics(
            timeout=timeout
        )

        topic = metadata.topics.get(self.topic)

        return bool(
            topic is not None
            and topic.error is None
            and topic.partitions
            and all(
                partition.leader >= 0
                for partition in topic.partitions.values()
            )
        )