import pytest

from backend.app.core.config import settings


@pytest.fixture(autouse=True)
def disable_live_kafka(monkeypatch):
    # Prevent tests from publishing live analytics
    monkeypatch.setattr(
        settings,
        "kafka_enabled",
        False,
    )