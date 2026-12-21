from time import perf_counter

from starlette.types import ASGIApp, Receive, Scope, Send

from backend.app.core.metrics import (
    HttpMetrics,
    current_http_metrics,
)


STANDARD_METHODS = {
    "GET",
    "POST",
    "PUT",
    "PATCH",
    "DELETE",
    "HEAD",
    "OPTIONS",
    "TRACE",
    "CONNECT",
}


class PrometheusMiddleware:

    def __init__(
        self,
        app: ASGIApp,
        metrics: HttpMetrics,
    ):
        self.app = app
        self.metrics = metrics

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        if (
            scope["type"] != "http"
            or scope.get("path") == "/metrics"
        ):
            await self.app(scope, receive, send)
            return

        started_at = perf_counter()

        status_code = 500

        method = scope["method"]

        if method not in STANDARD_METHODS:
            method = "OTHER"

        self.metrics.requests_in_progress.inc()

        # Share the registry with downstream request handlers.
        token = current_http_metrics.set(
            self.metrics
        )

        async def send_with_metrics(message):

            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

            await send(message)

        try:

            await self.app(
                scope,
                receive,
                send_with_metrics,
            )

        finally:

            duration = perf_counter() - started_at

            route = scope.get("route")

            route_path = (
                getattr(route, "path", None)
                or "<unmatched>"
            )

            try:

                self.metrics.requests_total.labels(
                    method=method,
                    route=route_path,
                    status_code=str(status_code),
                ).inc()

                self.metrics.request_duration.labels(
                    method=method,
                    route=route_path,
                ).observe(duration)

            finally:

                try:
                    self.metrics.requests_in_progress.dec()

                finally:
                    current_http_metrics.reset(token)