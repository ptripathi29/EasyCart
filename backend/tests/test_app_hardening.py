"""Stage A Batch 1: API docs gating, hardened CORS/hosts, TrustedHostMiddleware."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app

SECRET_URL = (
    "mysql+pymysql://app_user:s3cr3t-p%40ss@127.0.0.1:3306/easycart_db?charset=utf8mb4"
)


def make_settings(**overrides) -> Settings:
    return Settings(_env_file=None, database_url=SECRET_URL, **overrides)


def make_production_settings(**overrides) -> Settings:
    values = {
        "app_env": "production",
        "cors_origins": "https://shop.example",
        "allowed_hosts": "shop.example.com",
    }
    values.update(overrides)
    return make_settings(**values)


def make_hardened_settings(app_env: str, **overrides) -> Settings:
    """Any APP_ENV outside development/test must supply CORS + hosts."""
    values = {
        "app_env": app_env,
        "cors_origins": "https://shop.example",
        "allowed_hosts": "shop.example.com",
    }
    values.update(overrides)
    return make_settings(**values)


def test_docs_enabled_only_for_development_and_test() -> None:
    assert make_settings(app_env="development").docs_enabled is True
    assert make_settings(app_env="test").docs_enabled is True
    assert make_production_settings().docs_enabled is False
    assert make_hardened_settings("staging").docs_enabled is False
    assert make_hardened_settings("qa").docs_enabled is False


def test_docs_routes_available_in_development() -> None:
    app = create_app(make_settings(app_env="development"))
    client = TestClient(app)

    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_docs_routes_available_in_test_env() -> None:
    app = create_app(make_settings(app_env="test"))
    client = TestClient(app)

    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200


def test_docs_routes_disabled_in_production() -> None:
    app = create_app(make_production_settings())
    client = TestClient(app, base_url="http://shop.example.com")

    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


def test_docs_routes_disabled_for_staging_and_unknown_env() -> None:
    for env in ("staging", "qa"):
        app = create_app(make_hardened_settings(env))
        client = TestClient(app, base_url="http://shop.example.com")
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/docs").status_code == 404


def test_production_rejects_empty_cors_origins() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_production_settings(cors_origins="  ,  ")
    assert "CORS_ORIGINS" in str(exc_info.value)


def test_staging_rejects_empty_cors_origins() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_hardened_settings("staging", cors_origins="  ,  ")
    assert "CORS_ORIGINS" in str(exc_info.value)


def test_unknown_env_rejects_empty_cors_origins() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_hardened_settings("mystery", cors_origins="")
    assert "CORS_ORIGINS" in str(exc_info.value)


def test_production_rejects_wildcard_cors_origins() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_production_settings(cors_origins="*")
    assert "wildcard" in str(exc_info.value).lower()

    with pytest.raises(ValidationError):
        make_production_settings(cors_origins="https://*.example.com")


def test_staging_rejects_wildcard_cors_and_hosts() -> None:
    with pytest.raises(ValidationError):
        make_hardened_settings("staging", cors_origins="*")
    with pytest.raises(ValidationError):
        make_hardened_settings("staging", allowed_hosts="*")


def test_production_rejects_empty_allowed_hosts() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_production_settings(allowed_hosts="")
    assert "ALLOWED_HOSTS" in str(exc_info.value)


def test_unknown_env_rejects_empty_allowed_hosts() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_hardened_settings("preview", allowed_hosts="")
    assert "ALLOWED_HOSTS" in str(exc_info.value)


def test_production_rejects_wildcard_allowed_hosts() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_production_settings(allowed_hosts="*")
    assert "wildcard" in str(exc_info.value).lower()


def test_non_production_uses_default_allowed_hosts_when_unset() -> None:
    for env in ("development", "test"):
        settings = make_settings(app_env=env, allowed_hosts="")
        assert settings.allowed_hosts_list == ["localhost", "127.0.0.1", "testserver"]
        assert settings.is_relaxed_environment is True


def test_trusted_host_rejects_unapproved_host() -> None:
    app = create_app(
        make_settings(app_env="development", allowed_hosts="localhost,127.0.0.1")
    )
    evil = TestClient(app, base_url="http://evil.example", raise_server_exceptions=False)
    response = evil.get("/api/health")
    assert response.status_code == 400

    local = TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False)
    # Health still needs a DB; we only care that TrustedHost allows the host through.
    # A 503/200 from health is fine; 400 would mean the host was rejected.
    assert local.get("/api/health").status_code != 400


def test_cors_methods_include_cart_token_header_support() -> None:
    app = create_app(make_settings(app_env="development"))
    client = TestClient(app)
    response = client.options(
        "/api/v1/cart",
        headers={
            "Origin": "http://localhost:4200",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-cart-token",
        },
    )
    assert response.status_code == 200
    allow_headers = response.headers.get("access-control-allow-headers", "").lower()
    assert "x-cart-token" in allow_headers
    allow_methods = response.headers.get("access-control-allow-methods", "").upper()
    assert "PUT" not in allow_methods.split(", ")
    assert "POST" in allow_methods
