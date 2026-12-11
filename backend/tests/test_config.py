from app.core.config import Settings


def test_cors_origins_are_split_and_trimmed() -> None:
    settings = Settings(cors_origins=" http://a.test , http://b.test ,, ")

    assert settings.cors_origins_list == ["http://a.test", "http://b.test"]


def test_settings_read_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./other.db")
    monkeypatch.setenv("APP_ENV", "test")

    settings = Settings()

    assert settings.database_url == "sqlite:///./other.db"
    assert settings.app_env == "test"
