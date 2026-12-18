import logging

from backend.app.core.config import settings
from backend.app.storage import database
from backend.app.events.interaction_consumer import (
    InteractionEventConsumer,
)


logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


def main():
    database.open_pool()

    consumer = None

    try:
        consumer = InteractionEventConsumer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
        )

        consumer.run()

    except KeyboardInterrupt:
        logger.info("Stopping interaction consumer")

    finally:
        try:
            if consumer is not None:
                consumer.close()
        finally:
            database.close_pool()


if __name__ == "__main__":
    main()