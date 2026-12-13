import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.db.session import build_engine

SECRET = "s3cr3t-p@ss"
DEV_URL = f"mysql+pymysql://app_user:{SECRET}@127.0.0.1:3306/easycart_db?charset=utf8mb4"


def make_settings(**overrides) -> Settings:
    # _env_file=None: ignore any local .env so these tests are deterministic.
    return Settings(_env_file=None, database_url=DEV_URL, **overrides)


def test_cors_origins_are_split_and_trimmed() -> None:
    settings = make_settings(cors_origins=" http://a.test , http://b.test ,, ")

    assert settings.cors_origins_list == ["http://a.test", "http://b.test"]


def test_app_env_is_normalized_and_docs_flag_follows_allowlist() -> None:
    assert make_settings(app_env=" Development ").app_env == "development"
    assert make_settings(app_env="development").docs_enabled is True
    assert make_settings(app_env="test").docs_enabled is True
    production = make_settings(
        app_env="production",
        cors_origins="https://shop.example",
        allowed_hosts="shop.example.com",
    )
    assert production.docs_enabled is False
    assert production.is_production is True
    assert production.is_relaxed_environment is False


def test_rate_limits_must_be_at_least_one() -> None:
    with pytest.raises(ValidationError) as zero:
        make_settings(rate_limit_checkout_per_minute=0)
    assert "rate limits must be >= 1" in str(zero.value)

    with pytest.raises(ValidationError) as negative:
        make_settings(rate_limit_cart_create_per_minute=-1)
    assert "rate limits must be >= 1" in str(negative.value)

    with pytest.raises(ValidationError):
        make_settings(rate_limit_order_lookup_per_minute=0)

    ok = make_settings(rate_limit_checkout_per_minute=1)
    assert ok.rate_limit_checkout_per_minute == 1


def test_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DEV_URL)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_POOL_SIZE", "7")

    settings = Settings(_env_file=None)

    assert settings.database_url.get_secret_value() == DEV_URL
    assert settings.app_env == "test"
    assert settings.database_pool_size == 7


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_non_mysql_url_is_rejected_without_leaking_the_value() -> None:
    bad_url = f"postgresql://user:{SECRET}@localhost/db"

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None, database_url=bad_url)

    assert SECRET not in str(exc_info.value)


def test_credentials_are_not_exposed_in_repr() -> None:
    settings = make_settings(test_database_url=DEV_URL)

    assert SECRET not in repr(settings)
    assert SECRET not in str(settings)


def test_engine_uses_configured_pool_and_hides_password() -> None:
    settings = make_settings(
        database_pool_size=3, database_max_overflow=4, database_pool_recycle=600
    )

    engine = build_engine(DEV_URL, settings)  # lazy: does not connect

    assert engine.dialect.name == "mysql"
    assert engine.dialect.driver == "pymysql"
    assert engine.pool.size() == 3
    assert engine.pool._max_overflow == 4
    assert engine.pool._recycle == 600
    assert engine.pool._pre_ping is True
    assert SECRET not in repr(engine)
    assert SECRET not in engine.url.render_as_string(hide_password=True)
    engine.dispose()
