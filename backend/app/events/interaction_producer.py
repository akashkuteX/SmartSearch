import logging

from confluent_kafka import Producer, KafkaException

from backend.app.models.interaction import InteractionEvent
from backend.app.core.metrics import HttpMetrics


logger = logging.getLogger(__name__)


class InteractionEventProducer:

    def __init__(
        self,
        bootstrap_servers: str = "127.0.0.1:9092",
        topic: str = "user.events",
        producer=None,
        metrics: HttpMetrics | None = None,
    ):
        self.topic = topic
        self.metrics = metrics

        self.producer = (
            producer if producer is not None else Producer({
                "bootstrap.servers": bootstrap_servers,
                "client.id": "smartsearch-interactions",
                "enable.idempotence": True,
                "acks": "all",
                "linger.ms": 5,
                "message.timeout.ms": 5000,
                "queue.buffering.max.messages": 10000,
            })
        )

    @staticmethod
    def on_delivery(error, message):

        if error is not None:
            logger.warning(
                "Interaction delivery failed: %s",
                error,
            )

    def _observed_delivery_callback(self, error, message):

        if self.metrics is not None:

            self.metrics.kafka_delivery_total.labels(
                producer="interaction",
                outcome=(
                    "failed" if error is not None
                    else "delivered"
                ),
            ).inc()

        self.on_delivery(error, message)

    def publish(self, event: InteractionEvent) -> bool:

        queued = False

        try:

            # Preserve per-user partition ordering.
            self.producer.produce(
                topic=self.topic,
                key=event.user_id.encode("utf-8"),
                value=event.model_dump_json().encode("utf-8"),
                on_delivery=self._observed_delivery_callback,
            )

            queued = True

            if self.metrics is not None:

                self.metrics.kafka_submission_total.labels(
                    producer="interaction",
                    outcome="queued",
                ).inc()

            self.producer.poll(0)

            return True

        except (KafkaException, BufferError):

            if self.metrics is not None:

                if queued:

                    self.metrics.kafka_poll_errors_total.labels(
                        producer="interaction",
                    ).inc()

                else:

                    self.metrics.kafka_submission_total.labels(
                        producer="interaction",
                        outcome="failed",
                    ).inc()

            logger.exception(
                "Interaction publishing failed"
            )

            return False

    def close(self, timeout: float = 5.0) -> int:

        return self.producer.flush(timeout)

    def check_health(self, timeout: float = 0.5) -> bool:

        metadata = self.producer.list_topics(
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