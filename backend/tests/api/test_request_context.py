import json
import logging

from unittest.mock import patch
from uuid import UUID

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.core.logging import (
    JsonFormatter,
    get_request_id,
    request_id_context,
)

from backend.app.middleware.request_context import (
    RequestContextMiddleware,
    unhandled_error_response,
)


@pytest.fixture
def client():

    app = FastAPI()

    app.add_middleware(RequestContextMiddleware)

    app.add_exception_handler(
        Exception,
        unhandled_error_response,
    )

    @app.get("/test")
    def test_endpoint():
        return {
            "request_id": get_request_id()
        }

    @app.get("/failure")
    def failed_endpoint():
        raise RuntimeError("Test failure")

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as test_client:
        yield test_client


def test_request_id_generated(client):

    response = client.get("/test")

    assert response.status_code == 200

    request_id = response.headers["X-Request-ID"]

    UUID(request_id)

    assert response.json()["request_id"] == request_id


def test_incoming_request_id_preserved(client):

    response = client.get(
        "/test",
        headers={
            "X-Request-ID": "smartsearch-test-123"
        },
    )

    assert response.status_code == 200

    assert (
        response.headers["X-Request-ID"]
        == "smartsearch-test-123"
    )

    assert (
        response.json()["request_id"]
        == "smartsearch-test-123"
    )


def test_invalid_request_id_replaced(client):

    response = client.get(
        "/test",
        headers={
            "X-Request-ID": "invalid request id"
        },
    )

    request_id = response.headers["X-Request-ID"]

    assert request_id != "invalid request id"

    UUID(request_id)


def test_unique_request_ids(client):

    first = client.get("/test")

    second = client.get("/test")

    assert (
        first.headers["X-Request-ID"]
        != second.headers["X-Request-ID"]
    )


def test_request_logging(client):

    with patch(
        "backend.app.middleware.request_context.logger"
    ) as logger:

        response = client.get("/test?secret=example")

        assert response.status_code == 200

        logger.info.assert_called_once()

        fields = logger.info.call_args.kwargs["extra"]

        assert fields["method"] == "GET"
        assert fields["path"] == "/test"
        assert fields["status_code"] == 200
        assert fields["duration_ms"] >= 0


def test_failed_request_contains_request_id(client):

    response = client.get("/failure")

    assert response.status_code == 500

    UUID(response.headers["X-Request-ID"])

    assert "Test failure" not in response.text


def test_failed_request_logging(client):

    with patch(
        "backend.app.middleware.request_context.logger"
    ) as logger:

        response = client.get("/failure")

        assert response.status_code == 500

        logger.error.assert_called_once()

        fields = logger.error.call_args.kwargs["extra"]

        assert fields["status_code"] == 500

        assert fields["error_type"] == "RuntimeError"


def test_json_formatter():

    formatter = JsonFormatter()

    token = request_id_context.set("test-request-id")

    try:

        record = logging.LogRecord(
            name="backend.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )

        output = json.loads(
            formatter.format(record)
        )

        assert output["level"] == "INFO"
        assert output["message"] == "Test message"

        assert (
            output["request_id"]
            == "test-request-id"
        )

        assert "timestamp" in output

    finally:
        request_id_context.reset(token)