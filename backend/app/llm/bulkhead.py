from contextlib import contextmanager
from threading import BoundedSemaphore
from typing import Iterator

from backend.app.llm.exceptions import LLMBusyError


class LLMBulkhead:

    def __init__(self, max_concurrent: int = 1):

        if max_concurrent <= 0:
            raise ValueError(
                "Concurrency limit must be positive"
            )

        self._slots = BoundedSemaphore(max_concurrent)

    @contextmanager
    def slot(self) -> Iterator[None]:

        if not self._slots.acquire(blocking=False):

            raise LLMBusyError(
                "LLM concurrency capacity exhausted"
            )

        try:
            yield

        finally:
            self._slots.release()