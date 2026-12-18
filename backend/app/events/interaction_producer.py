import logging

from confluent_kafka import Producer, KafkaException

from backend.app.models.interaction import InteractionEvent


logger = logging.getLogger(__name__)


class InteractionEventProducer:

    def __init__(
        self,
        bootstrap_servers: str = "127.0.0.1:9092",
        topic: str = "user.events",
        producer=None,
    ):
        self.topic = topic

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
                "Interaction delivery failed: %s", error
            )

    def publish(self, event: InteractionEvent) -> bool:
        try:
            # Preserve per-user partition ordering
            self.producer.produce(
                topic=self.topic,
                key=event.user_id.encode("utf-8"),
                value=event.model_dump_json().encode("utf-8"),
                on_delivery=self.on_delivery,
            )

            self.producer.poll(0)
            return True

        except (KafkaException, BufferError):
            logger.exception("Interaction publishing failed")
            return False

    def close(self, timeout: float = 5.0) -> int:
        return self.producer.flush(timeout)