from dataclasses import dataclass
from math import ceil
from threading import Lock
from time import monotonic
from typing import Callable


@dataclass
class TokenBucket:
    tokens: float
    updated_at: float


class RateLimiter:

    def __init__(
        self,
        rate: float,
        burst: int,
        max_clients: int = 10000,
        clock: Callable[[], float] = monotonic,
    ):
        if rate <= 0 or burst <= 0 or max_clients <= 0:
            raise ValueError(
                "Rate limiter settings must be positive"
            )

        self.rate = rate
        self.burst = burst
        self.max_clients = max_clients

        self._clock = clock
        self._lock = Lock()
        self._buckets: dict[str, TokenBucket] = {}

        self._idle_timeout = max(
            60.0,
            burst / rate,
        )

        self._next_cleanup = (
            self._clock() + self._idle_timeout
        )

    def reset(self) -> None:
        """Clear all client rate-limiting state."""

        with self._lock:

            self._buckets.clear()

            self._next_cleanup = (
                self._clock() + self._idle_timeout
            )

    def _cleanup(self, now: float) -> None:

        if now < self._next_cleanup:
            return

        expired = [
            key
            for key, bucket in self._buckets.items()
            if now - bucket.updated_at >= self._idle_timeout
        ]

        for key in expired:
            del self._buckets[key]

        self._next_cleanup = now + self._idle_timeout

    def allow(self, client_id: str) -> tuple[bool, int]:

        with self._lock:
            now = self._clock()

            self._cleanup(now)

            bucket = self._buckets.get(client_id)

            if bucket is None:

                # Keep memory usage bounded.
                if len(self._buckets) >= self.max_clients:
                    return False, max(
                        1,
                        ceil(self._next_cleanup - now),
                    )

                bucket = TokenBucket(
                    tokens=float(self.burst),
                    updated_at=now,
                )

                self._buckets[client_id] = bucket

            elapsed = max(0.0, now - bucket.updated_at)

            # Refill tokens based on elapsed time.
            bucket.tokens = min(
                self.burst,
                bucket.tokens + elapsed * self.rate,
            )

            bucket.updated_at = now

            if bucket.tokens >= 1:
                bucket.tokens -= 1
                return True, 0

            retry_after = ceil(
                (1 - bucket.tokens) / self.rate
            )

            return False, max(1, retry_after)