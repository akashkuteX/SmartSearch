from pydantic_settings import BaseSettings, SettingsConfigDict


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

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()