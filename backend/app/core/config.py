from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MYSQL_URL_PREFIX = "mysql+pymysql://"


class Settings(BaseSettings):
    """Application settings, loaded from environment variables / a local .env file.

    Database URLs are SecretStr and input is hidden in validation errors, so credentials
    never show up in repr(), logs or error messages.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "EasyCart API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    cors_origins: str = "http://localhost:4200"

    # Required: there is intentionally no default, and no credentials in the code base.
    database_url: SecretStr
    test_database_url: SecretStr | None = None

    database_pool_size: int = 5
    database_max_overflow: int = 10
    database_pool_timeout: int = 30
    database_pool_recycle: int = 1800
    database_echo: bool = False

    @field_validator("database_url", "test_database_url")
    @classmethod
    def _require_mysql_pymysql_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().startswith(MYSQL_URL_PREFIX):
            raise ValueError(f"database URL must start with '{MYSQL_URL_PREFIX}'")
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
