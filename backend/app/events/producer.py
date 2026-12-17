import logging

from confluent_kafka import KafkaException, Producer

from backend.app.cache.key_builder import CacheKeyBuilder
from backend.app.models.events import SearchEvent


logger = logging.getLogger(__name__)


class SearchEventProducer:

    def __init__(
        self,
        bootstrap_servers: str = "127.0.0.1:9092",
        topic: str = "search.events",
        producer=None,
    ):
        self.topic = topic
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

    def publish(self, event: SearchEvent) -> bool:
        try:
            key = self.key_builder.normalize_query(
                event.query
            )

            # Queue the event without waiting for Kafka
            self._producer.produce(
                topic=self.topic,
                key=key.encode("utf-8"),
                value=event.model_dump_json().encode("utf-8"),
                on_delivery=self._delivery_callback,
            )

            # Process pending delivery callbacks
            self._producer.poll(0)

            return True

        except (KafkaException, BufferError):
            logger.warning(
                "Unable to queue search event",
                exc_info=True,
            )
            return False

    def close(self, timeout: float = 5.0) -> int:
        # Wait for pending messages during shutdown
        return self._producer.flush(timeout)