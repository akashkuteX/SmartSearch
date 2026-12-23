from backend.app.core.config import Settings


def create_settings():
    return Settings(
        _env_file=None,
        postgres_db="test_db",
        postgres_user="test_user",
        postgres_password="test_password",
    )


def test_default_kafka_topics(monkeypatch):
    monkeypatch.delenv(
        "KAFKA_SEARCH_TOPIC", raising=False
    )
    monkeypatch.delenv(
        "KAFKA_INTERACTION_TOPIC", raising=False
    )

    settings = create_settings()

    assert settings.kafka_search_topic == "search.events"
    assert settings.kafka_interaction_topic == "user.events"


def test_interaction_topic_environment_override(monkeypatch):
    monkeypatch.setenv(
        "KAFKA_INTERACTION_TOPIC",
        "custom.user.events",
    )

    settings = create_settings()

    assert (
        settings.kafka_interaction_topic
        == "custom.user.events"
    )