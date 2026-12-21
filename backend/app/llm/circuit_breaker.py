from enum import Enum
from threading import Lock
from time import monotonic
from typing import Callable, TypeVar

from backend.app.llm.exceptions import (
    LLMCircuitOpenError,
    LLMConnectionError,
    LLMTimeoutError,
    LLMResponseError,
)


T = TypeVar("T")


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
        clock: Callable[[], float] = monotonic,
    ):
        if failure_threshold <= 0:
            raise ValueError(
                "Failure threshold must be positive"
            )

        if recovery_timeout <= 0:
            raise ValueError(
                "Recovery timeout must be positive"
            )

        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout

        self._clock = clock
        self._lock = Lock()

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at = 0.0

        # Prevent older concurrent requests from
        # changing a newer circuit state.
        self._generation = 0

    @property
    def state(self) -> CircuitState:
        with self._lock:
            return self._state

    def _open(self) -> None:
        self._state = CircuitState.OPEN
        self._opened_at = self._clock()
        self._generation += 1

    def _acquire(self) -> int:
        with self._lock:

            if self._state == CircuitState.OPEN:

                elapsed = (
                    self._clock() - self._opened_at
                )

                if elapsed < self.recovery_timeout:
                    raise LLMCircuitOpenError(
                        "LLM circuit is open"
                    )

                # Allow exactly one recovery request.
                self._state = CircuitState.HALF_OPEN

            elif self._state == CircuitState.HALF_OPEN:

                raise LLMCircuitOpenError(
                    "LLM recovery request is in progress"
                )

            return self._generation

    def _record_success(self, generation: int) -> None:
        with self._lock:

            if generation != self._generation:
                return

            self._failure_count = 0

            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.CLOSED
                self._generation += 1

    def _record_failure(self, generation: int) -> None:
        with self._lock:

            if generation != self._generation:
                return

            if self._state == CircuitState.HALF_OPEN:
                self._open()
                return

            self._failure_count += 1

            if (
                self._failure_count
                >= self.failure_threshold
            ):
                self._open()

    def _record_aborted(self, generation: int) -> None:
        with self._lock:

            if generation != self._generation:
                return

            if self._state == CircuitState.HALF_OPEN:
                self._open()

    def call(
        self,
        operation: Callable[[], T],
    ) -> T:

        generation = self._acquire()

        # Never hold the circuit lock during network I/O.
        try:
            result = operation()

        except (LLMConnectionError, LLMTimeoutError):
            self._record_failure(generation)
            raise

        except LLMResponseError:
            # The provider responded, even though its
            # response was unusable.
            self._record_success(generation)
            raise

        except BaseException:
            # Release an unsuccessful recovery attempt
            # without suppressing unexpected exceptions.
            self._record_aborted(generation)
            raise

        else:
            self._record_success(generation)
            return result