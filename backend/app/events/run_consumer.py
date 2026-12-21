import logging

from prometheus_client import start_http_server

from backend.app.core.config import settings
from backend.app.events.consumer import SearchEventConsumer
from backend.app.events.consumer_metrics import ConsumerMetrics
from backend.app.storage.database import open_pool, close_pool


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)


def main():

    consumer = None

    open_pool()

    try:
        metrics = ConsumerMetrics(worker="search")

        start_http_server(
            port=settings.kafka_search_metrics_port,
            addr=settings.kafka_worker_metrics_host,
            registry=metrics.registry,
        )

        consumer = SearchEventConsumer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            topic=settings.kafka_search_topic,
            metrics=metrics,
            max_attempts=settings.kafka_consumer_max_attempts,
            retry_delay=settings.kafka_consumer_retry_delay,
        )

        consumer.run()

    except KeyboardInterrupt:
        logger.info("Consumer shutdown requested")

    except Exception:
        logger.exception("Consumer stopped unexpectedly")
        raise

    finally:
        try:
            if consumer is not None:
                consumer.close()
        finally:
            close_pool()


if __name__ == "__main__":
    main()