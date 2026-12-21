import logging
import re

from time import perf_counter
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from backend.app.core.logging import request_id_context


logger = logging.getLogger(__name__)

REQUEST_ID_PATTERN = re.compile(
    r"^[a-zA-Z0-9_.-]{1,64}$"
)


class RequestContextMiddleware:

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)

        incoming_id = headers.get("x-request-id")

        if (
            incoming_id
            and REQUEST_ID_PATTERN.fullmatch(incoming_id)
        ):
            request_id = incoming_id
        else:
            request_id = str(uuid4())

        scope.setdefault("state", {})["request_id"] = request_id

        token = request_id_context.set(request_id)

        started_at = perf_counter()

        status_code = 500
        error_type = None

        async def send_with_request_id(message):

            nonlocal status_code

            if message["type"] == "http.response.start":

                status_code = message["status"]

                response_headers = MutableHeaders(
                    scope=message
                )

                response_headers["X-Request-ID"] = request_id

            await send(message)

        try:
            await self.app(
                scope,
                receive,
                send_with_request_id,
            )

        except Exception as error:

            error_type = type(error).__name__

            raise

        finally:

            duration_ms = round(
                (perf_counter() - started_at) * 1000,
                2,
            )

            # Log route templates instead of raw URLs.
            route = scope.get("route")

            path = (
                getattr(route, "path", None)
                or "<unmatched>"
            )

            fields = {
                "method": scope["method"],
                "path": path,
                "status_code": status_code,
                "duration_ms": duration_ms,
            }

            try:
                if error_type is not None:

                    fields["error_type"] = error_type

                    logger.error(
                        "request_failed",
                        extra=fields,
                    )

                elif status_code >= 500:

                    logger.error(
                        "request_completed",
                        extra=fields,
                    )

                else:

                    logger.info(
                        "request_completed",
                        extra=fields,
                    )

            finally:
                request_id_context.reset(token)


async def unhandled_error_response(
    request: Request,
    exc: Exception,
) -> PlainTextResponse:

    request_id = getattr(
        request.state,
        "request_id",
        str(uuid4()),
    )

    return PlainTextResponse(
        "Internal Server Error",
        status_code=500,
        headers={
            "X-Request-ID": request_id,
        },
    )