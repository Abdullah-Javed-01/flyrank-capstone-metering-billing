from functools import lru_cache

from pydantic import Field, model_validator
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

    pricing_api_call_micro_units: int = Field(
        default=100,
        ge=0,
    )
    pricing_input_token_micro_units: int = Field(
        default=2,
        ge=0,
    )
    pricing_cached_input_token_micro_units: int = Field(
        default=1,
        ge=0,
    )
    pricing_output_token_micro_units: int = Field(
        default=8,
        ge=0,
    )

    usage_audit_poll_seconds: float = Field(
        default=1.0,
        gt=0,
    )
    usage_audit_work_seconds: float = Field(
        default=2.0,
        ge=0,
    )
    usage_audit_max_attempts: int = Field(
        default=3,
        ge=1,
        le=10,
    )

    @model_validator(mode="after")
    def validate_pricing(self):
        if (
            self.pricing_cached_input_token_micro_units
            >= self.pricing_input_token_micro_units
        ):
            raise ValueError(
                "Cached input token pricing must be cheaper "
                "than fresh input token pricing."
            )

        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
