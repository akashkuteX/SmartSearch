from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Self


class Settings(BaseSettings):
    postgres_db: str
    postgres_user: str
    postgres_password: str
    postgres_host: str = "localhost"
    postgres_port: int = 5434

    opensearch_host: str = "http://localhost:9201"

    db_pool_min_size: int = 2
    db_pool_max_size: int = 10
    db_pool_timeout: float = 5.0

    # API rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests_per_second: float = Field(
        default=10.0, gt=0
    )
    rate_limit_burst: int = Field(default=20, gt=0)
    rate_limit_max_clients: int = Field(
        default=10000, gt=0
    )

    # Concurrency protection
    api_max_concurrent_requests: int = Field(
        default=8, gt=0
    )

    llm_max_concurrent_requests: int = Field(
        default=1, gt=0
    )

    # Ollama configuration
    ollama_host: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:1.7b"

    ollama_timeout: float = Field(default=30.0, gt=0)

    # Interactive search reliability
    ollama_search_timeout: float = Field(default=8.0, gt=0)

    llm_circuit_failure_threshold: int = Field(default=3, gt=0)
    llm_circuit_recovery_timeout: float = Field(default=30.0, gt=0)

    # Cache configuration
    cache_enabled: bool = True
    cache_version: str = Field(default="v1", min_length=1)

    # L1 in-memory cache
    cache_l1_maxsize: int = Field(default=1000, gt=0)
    cache_l1_ttl: int = Field(default=300, gt=0)

    # L2 distributed cache
    cache_l2_ttl: int = Field(default=3600, gt=0)
    redis_url: str = "redis://127.0.0.1:6381/0"
    redis_timeout: float = Field(default=0.5, gt=0)
    cache_refresh_interval: int = 300

    # Kafka consumer reliability
    kafka_consumer_max_attempts: int = Field(
        default=3, ge=1, le=5
    )

    kafka_consumer_retry_delay: float = Field(
        default=0.25, ge=0, le=2
    )

    # Independent worker metrics servers
    kafka_worker_metrics_host: str = "127.0.0.1"

    kafka_search_metrics_port: int = Field(
        default=9101, ge=1, le=65535
    )

    kafka_interaction_metrics_port: int = Field(
        default=9102, ge=1, le=65535
    )

    # Dependency health probes
    readiness_timeout: float = Field(
        default=0.5, gt=0
    )

    # Kafka configuration
    kafka_enabled: bool = True
    kafka_bootstrap_servers: str = "127.0.0.1:9092"
    kafka_search_topic: str = Field(
    default="search.events",
    min_length=1,
)
    kafka_interaction_topic: str = Field(
    default="user.events",
    min_length=1,
)

    # Semantic cache
    cache_semantic_ttl: int = Field(default=86400, gt=0)
    cache_similarity_threshold: float = Field(
        default=0.90,
        ge=0,
        le=1,
    )
    cache_semantic_index: str = "smartsearch-query-cache-v1"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_cache_settings(self) -> Self:
        # Reject blank cache versions
        if not self.cache_version.strip():
            raise ValueError("Cache version cannot be blank")

        # Validate cache tier lifetimes
        if self.cache_l1_ttl > self.cache_l2_ttl:
            raise ValueError("L1 TTL cannot exceed L2 TTL")

        if self.cache_l2_ttl > self.cache_semantic_ttl:
            raise ValueError("L2 TTL cannot exceed semantic TTL")

        return self


settings = Settings()