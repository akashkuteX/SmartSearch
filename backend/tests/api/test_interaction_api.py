from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.interactions import router
from backend.app.api.dependencies import (
    get_interaction_producer,
)


@pytest.fixture
def producer():
    mock = MagicMock()
    mock.publish.return_value = True
    return mock


@pytest.fixture
def app(producer):
    app = FastAPI()
    app.include_router(router)

    app.dependency_overrides[
        get_interaction_producer
    ] = lambda: producer

    return app


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def payload():
    return {
        "event_id": str(uuid4()),
        "user_id": "test-user",
        "product_id": str(uuid4()),
        "event_type": "click",
    }


def test_interaction_accepted(client, payload, producer):
    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 202
    assert response.json()["status"] == "accepted"
    assert response.json()["event_id"] == payload["event_id"]

    producer.publish.assert_called_once()


def test_correct_event_published(client, payload, producer):
    client.post("/v1/interactions", json=payload)

    event = producer.publish.call_args.args[0]

    assert str(event.event_id) == payload["event_id"]
    assert event.user_id == payload["user_id"]
    assert str(event.product_id) == payload["product_id"]
    assert event.event_type.value == "click"
    assert event.schema_version == 1


def test_generated_event_id(client, payload):
    del payload["event_id"]

    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 202
    assert response.json()["event_id"]


@pytest.mark.parametrize(
    "event_type",
    [
        "impression",
        "click",
        "wishlist",
        "add_to_cart",
        "purchase",
    ],
)
def test_supported_event_types(client, payload, event_type):
    payload["event_type"] = event_type

    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 202


@pytest.mark.parametrize(
    "field,value",
    [
        ("user_id", ""),
        ("user_id", "   "),
        ("user_id", "x" * 129),
        ("product_id", "invalid"),
        ("event_type", "invalid"),
        ("event_id", "invalid"),
    ],
)
def test_invalid_request(
    client, payload, producer, field, value
):
    payload[field] = value

    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 422
    producer.publish.assert_not_called()


@pytest.mark.parametrize(
    "field",
    ["weight", "schema_version", "occurred_at"],
)
def test_server_controlled_fields(client, payload, field):
    payload[field] = 100

    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 422


def test_producer_unavailable(app, client, payload):
    app.dependency_overrides[
        get_interaction_producer
    ] = lambda: None

    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 503


def test_publish_failure(client, payload, producer):
    producer.publish.return_value = False

    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 503


def test_publish_exception(client, payload, producer):
    producer.publish.side_effect = RuntimeError()

    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 503


def test_user_id_normalization(client, payload, producer):
    payload["user_id"] = "  test-user  "

    response = client.post(
        "/v1/interactions", json=payload
    )

    assert response.status_code == 202

    event = producer.publish.call_args.args[0]

    assert event.user_id == "test-user"


def test_retry_preserves_event_id(client, payload, producer):
    first = client.post("/v1/interactions", json=payload)
    second = client.post("/v1/interactions", json=payload)

    assert first.status_code == 202
    assert second.status_code == 202

    assert first.json()["event_id"] == second.json()["event_id"]
    assert producer.publish.call_count == 2