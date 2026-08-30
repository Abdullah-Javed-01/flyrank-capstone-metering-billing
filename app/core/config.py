from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "FlyRank Usage Metering & Billing Engine"
    app_version: str = "0.1.0"
    environment: str = "development"

    database_url: str = (
        "postgresql+psycopg://postgres:change_me_local_only"
        "@localhost:5432/metering_billing"
    )

    app_base_url: str = "http://localhost:8000"

    billing_provider_mode: str = "mock"
    stripe_secret_key: str = "replace_with_test_key_if_available"
    stripe_webhook_secret: str = "replace_with_test_or_fixture_secret"
    stripe_pro_price_id: str = "price_flyrank_pro_mock"
    stripe_webhook_tolerance_seconds: int = 300

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
