from threading import BoundedSemaphore

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Scope, Receive, Send

from backend.app.core.rate_limiter import RateLimiter


class TrafficControlMiddleware:

    def __init__(
        self,
        app: ASGIApp,
        rate_limiter: RateLimiter | None = None,
        max_concurrent_requests: int = 8,
    ):
        if max_concurrent_requests <= 0:
            raise ValueError(
                "Concurrency limit must be positive"
            )

        self.app = app
        self.rate_limiter = rate_limiter

        self._slots = BoundedSemaphore(
            max_concurrent_requests
        )

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        # Protect application endpoints without blocking
        # health checks, metrics or preflight requests.
        if (
            scope["type"] != "http"
            or not scope.get("path", "").startswith("/v1/")
            or scope.get("method") == "OPTIONS"
        ):
            await self.app(scope, receive, send)
            return

        if self.rate_limiter is not None:

            client = scope.get("client")

            client_id = (
                client[0] if client else "unknown"
            )

            allowed, retry_after = (
                self.rate_limiter.allow(client_id)
            )

            if not allowed:

                response = JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limit exceeded",
                    },
                    headers={
                        "Retry-After": str(retry_after),
                    },
                )

                await response(scope, receive, send)
                return

        # Reject overload rather than queue indefinitely.
        if not self._slots.acquire(blocking=False):

            response = JSONResponse(
                status_code=503,
                content={
                    "detail": "Service temporarily overloaded",
                },
                headers={
                    "Retry-After": "1",
                },
            )

            await response(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)

        finally:
            self._slots.release()