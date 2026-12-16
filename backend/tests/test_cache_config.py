import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def make_settings(**overrides):
    # Isolate test configuration
    values = {
        "postgres_db": "test_db",
        "postgres_user": "test_user",
        "postgres_password": "test_password",
    }

    values.update(overrides)

    return Settings(_env_file=None, **values)


@pytest.fixture(autouse=True)
def isolate_environment(monkeypatch):
    # Remove cache environment overrides
    for field in Settings.model_fields:
        monkeypatch.delenv(field.upper(), raising=False)


# Verify default cache settings
def test_cache_defaults():
    config = make_settings()

    assert config.cache_enabled is True
    assert config.cache_version == "v1"
    assert config.cache_l1_maxsize == 1000
    assert config.cache_l1_ttl == 300
    assert config.cache_l2_ttl == 3600
    assert config.cache_semantic_ttl == 86400
    assert config.cache_similarity_threshold == 0.90
    assert config.redis_url == "redis://127.0.0.1:6381/0"
    assert config.redis_timeout == 0.5
    assert config.cache_semantic_index == "smartsearch-query-cache-v1"


# Verify cache can be disabled
def test_cache_disabled():
    config = make_settings(cache_enabled=False)

    assert config.cache_enabled is False


# Verify custom cache version
def test_custom_version():
    config = make_settings(cache_version="v2")

    assert config.cache_version == "v2"


# Reject invalid positive settings
@pytest.mark.parametrize(
    "field",
    [
        "cache_l1_maxsize",
        "cache_l1_ttl",
        "cache_l2_ttl",
        "cache_semantic_ttl",
        "redis_timeout",
    ],
)
@pytest.mark.parametrize("value", [0, -1])
def test_invalid_positive_settings(field, value):
    with pytest.raises(ValidationError):
        make_settings(**{field: value})


# Reject invalid similarity thresholds
@pytest.mark.parametrize("threshold", [-0.1, 1.1])
def test_invalid_similarity_threshold(threshold):
    with pytest.raises(ValidationError):
        make_settings(
            cache_similarity_threshold=threshold
        )


# Accept similarity boundary values
@pytest.mark.parametrize("threshold", [0.0, 1.0])
def test_valid_similarity_boundaries(threshold):
    config = make_settings(
        cache_similarity_threshold=threshold
    )

    assert config.cache_similarity_threshold == threshold


# Reject blank cache versions
@pytest.mark.parametrize("version", ["", "   "])
def test_invalid_cache_version(version):
    with pytest.raises(ValidationError):
        make_settings(cache_version=version)


# Reject invalid L1 lifetime
def test_l1_ttl_exceeds_l2():
    with pytest.raises(ValidationError):
        make_settings(
            cache_l1_ttl=4000,
            cache_l2_ttl=3600,
        )


# Reject invalid L2 lifetime
def test_l2_ttl_exceeds_semantic():
    with pytest.raises(ValidationError):
        make_settings(
            cache_l2_ttl=90000,
            cache_semantic_ttl=86400,
        )


# Accept equal tier lifetimes
def test_equal_ttls():
    config = make_settings(
        cache_l1_ttl=300,
        cache_l2_ttl=300,
        cache_semantic_ttl=300,
    )

    assert config.cache_l1_ttl == config.cache_l2_ttl
    assert config.cache_l2_ttl == config.cache_semantic_ttl


# Verify environment variable overrides
def test_environment_override(monkeypatch):
    monkeypatch.setenv("CACHE_L1_MAXSIZE", "500")
    monkeypatch.setenv("CACHE_VERSION", "v2")
    monkeypatch.setenv("CACHE_ENABLED", "false")

    config = make_settings()

    assert config.cache_l1_maxsize == 500
    assert config.cache_version == "v2"
    assert config.cache_enabled is False