from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.app import main as main_module


@pytest.fixture
def ready_client(monkeypatch):

    app = main_module.app

    search_client = Mock()

    search_client.cluster.health.return_value = {
        "status": "green",
    }

    redis_client = Mock()
    redis_client.ping.return_value = True

    producer = Mock()
    producer.check_health.return_value = True

    monkeypatch.setattr(
        main_module,
        "check_database",
        lambda timeout=None: True,
    )

    monkeypatch.setattr(
        main_module,
        "check_ollama",
        lambda **kwargs: True,
    )

    monkeypatch.setattr(
        main_module.settings,
        "cache_enabled",
        True,
    )

    monkeypatch.setattr(
        main_module.settings,
        "kafka_enabled",
        True,
    )

    resources = {
        "readiness_search_client": search_client,
        "redis_client": redis_client,
        "cache_manager": Mock(),
        "event_producer": producer,
        "interaction_producer": producer,
    }

    for name, resource in resources.items():

        monkeypatch.setattr(
            app.state,
            name,
            resource,
            raising=False,
        )

    return TestClient(app)


def test_readiness_all_healthy(ready_client):

    response = ready_client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["degraded"] is False


def test_database_failure_returns_503(
    ready_client,
    monkeypatch,
):

    monkeypatch.setattr(
        main_module,
        "check_database",
        lambda timeout=None: False,
    )

    response = ready_client.get("/ready")

    assert response.status_code == 503


def test_opensearch_failure_returns_503(
    ready_client,
    monkeypatch,
):

    monkeypatch.setattr(
        main_module,
        "check_opensearch",
        lambda client: False,
    )

    response = ready_client.get("/ready")

    assert response.status_code == 503


def test_ollama_failure_keeps_api_ready(
    ready_client,
    monkeypatch,
):

    monkeypatch.setattr(
        main_module,
        "check_ollama",
        lambda **kwargs: False,
    )

    response = ready_client.get("/ready")

    assert response.status_code == 200
    assert response.json()["degraded"] is True


def test_disabled_cache_not_degraded(
    ready_client,
    monkeypatch,
):

    monkeypatch.setattr(
        main_module.settings,
        "cache_enabled",
        False,
    )

    response = ready_client.get("/ready")

    assert response.status_code == 200
    assert response.json()["degraded"] is False

    assert (
        response.json()["dependencies"]["redis"]
        == "disabled"
    )


def test_liveness_independent_of_database(
    ready_client,
    monkeypatch,
):

    monkeypatch.setattr(
        main_module,
        "check_database",
        lambda timeout=None: False,
    )

    response = ready_client.get("/health")

    assert response.status_code == 200