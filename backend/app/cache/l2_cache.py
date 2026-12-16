import logging
from datetime import datetime, timezone
from math import floor

from pydantic import ValidationError
from redis import Redis
from redis.exceptions import RedisError

from backend.app.models.cache import CachedEnrichment


logger = logging.getLogger(__name__)


class L2Cache:
    def __init__(
        self,
        client: Redis,
        ttl: int = 3600,
        version: str = "v1",
    ):
        if ttl <= 0:
            raise ValueError("Cache TTL must be positive")

        if not version.strip():
            raise ValueError("Cache version cannot be blank")

        self._client = client
        self.ttl = ttl
        self.version = version.strip()

    def get(self, key: str) -> CachedEnrichment | None:
        try:
            # Retrieve serialized cache entry
            raw = self._client.get(key)

            if raw is None:
                return None

            # Deserialize and validate cached data
            entry = CachedEnrichment.model_validate_json(raw)

            if entry.is_expired():
                return None

            if entry.version != self.version:
                return None

            return entry

        except ValidationError:
            logger.warning("Invalid Redis cache entry")
            return None

        except RedisError as error:
            logger.warning(
                "Redis cache read failed: %s",
                type(error).__name__,
            )
            return None

    def set(self, key: str, entry: CachedEnrichment) -> bool:
        # Reject incompatible entries
        if entry.version != self.version:
            return False

        # Preserve original absolute expiration
        remaining = floor(
            (
                entry.expires_at
                - datetime.now(timezone.utc)
            ).total_seconds()
        )

        effective_ttl = min(self.ttl, remaining)

        if effective_ttl <= 0:
            return False

        try:
            # Store value and expiration atomically
            return bool(
                self._client.set(
                    key,
                    entry.model_dump_json(),
                    ex=effective_ttl,
                )
            )

        except RedisError as error:
            logger.warning(
                "Redis cache write failed: %s",
                type(error).__name__,
            )
            return False

    def delete(self, key: str) -> bool:
        try:
            return bool(self._client.delete(key))

        except RedisError as error:
            logger.warning(
                "Redis cache deletion failed: %s",
                type(error).__name__,
            )
            return False

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())

        except RedisError:
            return False