from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from backend.app.core.config import settings


def create_redis_client() -> Redis:
    # Create a bounded Redis connection pool
    return Redis.from_url(
        settings.redis_url,
        socket_timeout=settings.redis_timeout,
        socket_connect_timeout=settings.redis_timeout,
        decode_responses=True,
        max_connections=20,
        retry=Retry(NoBackoff(), 0),
        retry_on_timeout=False,
    )