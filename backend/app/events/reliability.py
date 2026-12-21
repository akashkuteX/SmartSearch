import logging
from time import sleep
from typing import Callable, TypeVar

from psycopg import OperationalError
from psycopg.errors import (
    SerializationFailure,
    DeadlockDetected,
)
from psycopg_pool import PoolTimeout


logger = logging.getLogger(__name__)

T = TypeVar("T")


TRANSIENT_ERRORS = (
    OperationalError,
    SerializationFailure,
    DeadlockDetected,
    PoolTimeout,
)


def persist_with_retry(
    operation: Callable[[], T],
    max_attempts: int = 3,
    initial_delay: float = 0.25,
    on_retry: Callable[[], None] | None = None,
    sleeper: Callable[[float], None] = sleep,
) -> T:

    if max_attempts < 1:
        raise ValueError("At least one attempt is required")

    if initial_delay < 0:
        raise ValueError("Retry delay cannot be negative")

    for attempt in range(1, max_attempts + 1):

        try:
            return operation()

        except TRANSIENT_ERRORS as exc:

            if attempt == max_attempts:

                logger.error(
                    "Persistence attempts exhausted: %s",
                    type(exc).__name__,
                )

                raise

            delay = min(
                initial_delay * (2 ** (attempt - 1)),
                5.0,
            )

            logger.warning(
                "Transient persistence failure: "
                "attempt=%s retry_in=%.2fs error=%s",
                attempt,
                delay,
                type(exc).__name__,
            )

            if on_retry is not None:
                on_retry()

            sleeper(delay)

    raise RuntimeError("Unreachable retry state")