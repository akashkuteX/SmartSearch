import logging

from prometheus_client import start_http_server

from backend.app.core.config import settings
from backend.app.storage import database
from backend.app.events.consumer_metrics import ConsumerMetrics

from backend.app.events.interaction_consumer import (
    InteractionEventConsumer,
)


logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


def main():

    consumer = None

    database.open_pool()

    try:
        metrics = ConsumerMetrics(worker="interaction")

        start_http_server(
            port=settings.kafka_interaction_metrics_port,
            addr=settings.kafka_worker_metrics_host,
            registry=metrics.registry,
        )

        consumer = InteractionEventConsumer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            topic=settings.kafka_interaction_topic,
            metrics=metrics,
            max_attempts=settings.kafka_consumer_max_attempts,
            retry_delay=settings.kafka_consumer_retry_delay,
        )

        consumer.run()

    except KeyboardInterrupt:
        logger.info("Stopping interaction consumer")

    except Exception:
        logger.exception("Interaction consumer stopped")
        raise

    finally:
        try:
            if consumer is not None:
                consumer.close()
        finally:
            database.close_pool()


if __name__ == "__main__":
    main()