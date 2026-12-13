from functools import lru_cache

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MYSQL_URL_PREFIX = "mysql+pymysql://"

# Non-production defaults so TestClient (`testserver`) and local E2E keep working
# when ALLOWED_HOSTS is unset. Only these envs skip hardened CORS/host validation.
_DEFAULT_DEV_ALLOWED_HOSTS = ("localhost", "127.0.0.1", "testserver")
_RELAXED_ENVS = frozenset({"development", "test"})
_DOCS_ENABLED_ENVS = _RELAXED_ENVS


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
    # Comma-separated Host header values. Empty → development/test defaults only.
    allowed_hosts: str = ""

    # Required: there is intentionally no default, and no credentials in the code base.
    database_url: SecretStr
    test_database_url: SecretStr | None = None

    database_pool_size: int = 5
    database_max_overflow: int = 10
    database_pool_timeout: int = 30
    database_pool_recycle: int = 1800
    database_echo: bool = False

    # Rate limits (requests per rolling 60s window, per client IP, per route bucket).
    rate_limit_order_lookup_per_minute: int = 30
    rate_limit_cart_create_per_minute: int = 20
    rate_limit_checkout_per_minute: int = 10
    # Comma-separated peer IPs allowed to set X-Real-IP (reverse proxy only).
    trusted_proxy_ips: str = ""

    @field_validator("database_url", "test_database_url")
    @classmethod
    def _require_mysql_pymysql_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().startswith(MYSQL_URL_PREFIX):
            raise ValueError(f"database URL must start with '{MYSQL_URL_PREFIX}'")
        return value

    @field_validator("app_env", mode="before")
    @classmethod
    def _normalize_app_env(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator(
        "rate_limit_order_lookup_per_minute",
        "rate_limit_cart_create_per_minute",
        "rate_limit_checkout_per_minute",
    )
    @classmethod
    def _require_positive_rate_limit(cls, value: int) -> int:
        if value < 1:
            raise ValueError("rate limits must be >= 1")
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_relaxed_environment(self) -> bool:
        """True only for explicitly recognized local/test environments."""
        return self.app_env in _RELAXED_ENVS

    @property
    def docs_enabled(self) -> bool:
        """OpenAPI UI/JSON only for explicitly recognized development/test envs."""
        return self.app_env in _DOCS_ENABLED_ENVS

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_hosts_list(self) -> list[str]:
        parsed = [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]
        if parsed:
            return parsed
        if self.is_relaxed_environment:
            return list(_DEFAULT_DEV_ALLOWED_HOSTS)
        # Fail closed: staging/production/unknown must set ALLOWED_HOSTS explicitly.
        return []

    @model_validator(mode="after")
    def _validate_hardened_network_settings(self) -> "Settings":
        # development / test keep local defaults; every other APP_ENV is fail-closed.
        if self.is_relaxed_environment:
            return self

        origins = self.cors_origins_list
        if not origins:
            raise ValueError(
                "APP_ENV other than development/test requires a non-empty "
                "CORS_ORIGINS allowlist (comma-separated absolute origins)."
            )
        if any(origin == "*" or "*" in origin for origin in origins):
            raise ValueError(
                "CORS_ORIGINS must not contain wildcards (*) when "
                "APP_ENV is not development or test."
            )

        hosts = self.allowed_hosts_list
        if not hosts:
            raise ValueError(
                "APP_ENV other than development/test requires a non-empty "
                "ALLOWED_HOSTS allowlist (comma-separated hostnames)."
            )
        if any(host == "*" or "*" in host for host in hosts):
            raise ValueError(
                "ALLOWED_HOSTS must not contain wildcards (*) when "
                "APP_ENV is not development or test."
            )

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
