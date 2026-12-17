import logging

from backend.app.core.config import settings
from backend.app.events.consumer import SearchEventConsumer
from backend.app.storage.database import open_pool, close_pool


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)


def main():

    open_pool()

    consumer = None

    try:
        consumer = SearchEventConsumer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            topic=settings.kafka_search_topic,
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