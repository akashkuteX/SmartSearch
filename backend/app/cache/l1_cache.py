from threading import RLock
from time import monotonic
from typing import Callable

from cachetools import TTLCache

from backend.app.models.cache import CachedEnrichment


class L1Cache:
    def __init__(
        self,
        maxsize: int = 1000,
        ttl: int = 300,
        version: str = "v1",
        timer: Callable[[], float] = monotonic,
    ):
        if maxsize <= 0:
            raise ValueError("Cache capacity must be positive")

        if ttl <= 0:
            raise ValueError("Cache TTL must be positive")

        if not version.strip():
            raise ValueError("Cache version cannot be blank")

        self.version = version.strip()

        # Combine TTL expiration and LRU eviction
        self._cache = TTLCache(
            maxsize=maxsize,
            ttl=ttl,
            timer=timer,
        )

        # Synchronize concurrent cache operations
        self._lock = RLock()

    def get(self, key: str) -> CachedEnrichment | None:
        with self._lock:
            entry = self._cache.get(key)

            if entry is None:
                return None

            # Reject expired or incompatible entries
            if entry.is_expired() or entry.version != self.version:
                self._cache.pop(key, None)
                return None

            # Protect internal cached state
            return entry.model_copy(deep=True)

    def set(self, key: str, entry: CachedEnrichment) -> bool:
        with self._lock:
            # Reject invalid cache entries
            if entry.is_expired() or entry.version != self.version:
                return False

            # Store an independent copy
            self._cache[key] = entry.model_copy(deep=True)

            return True

    def delete(self, key: str) -> bool:
        with self._lock:
            return self._cache.pop(key, None) is not None

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

    def size(self) -> int:
        with self._lock:
            return len(self._cache)