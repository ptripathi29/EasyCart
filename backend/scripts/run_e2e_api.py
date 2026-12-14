"""
Start the FastAPI app bound to easycart_test_db for Playwright E2E.

Overrides DATABASE_URL with TEST_DATABASE_URL before importing the app.
Refuses to start unless TEST_DATABASE_URL names exactly easycart_test_db
and that database is different from DATABASE_URL. Error text never includes
the connection URL or password.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import make_url

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

# Load settings from .env without binding the app engine yet.
from app.core.config import Settings  # noqa: E402

ALLOWED_TEST_DB = "easycart_test_db"
FORBIDDEN_DEV_DB = "easycart_db"


def _database_name(url: str) -> str:
    """Return only the database name. Callers must not print ``url``."""
    return make_url(url).database or ""


def _require_test_database_url(settings: Settings) -> str:
    """Return the test URL, or exit before the API can touch another database.

    Matches ``e2e_db.py``: the test name must be exactly ``easycart_test_db``,
    and it must not be the same database named by ``DATABASE_URL``.
    """
    if settings.test_database_url is None:
        raise SystemExit("TEST_DATABASE_URL is required to run the E2E API server.")

    test_url = settings.test_database_url.get_secret_value()
    test_name = _database_name(test_url)
    dev_name = _database_name(settings.database_url.get_secret_value())

    if test_name != ALLOWED_TEST_DB:
        raise SystemExit(
            f"Refusing to start E2E API: TEST_DATABASE_URL database is {test_name!r}, "
            f"expected {ALLOWED_TEST_DB!r}."
        )
    if test_name == FORBIDDEN_DEV_DB or test_name == dev_name:
        raise SystemExit(
            "Refusing to start E2E API: TEST_DATABASE_URL must not point at the "
            "development database."
        )
    return test_url


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    settings = Settings()
    test_url = _require_test_database_url(settings)

    # Force the running app onto the test database (never easycart_db).
    os.environ["DATABASE_URL"] = test_url
    os.environ["APP_ENV"] = "test"
    # Same-origin Angular proxy still benefits from an explicit CORS allowlist if needed.
    os.environ.setdefault("CORS_ORIGINS", "http://127.0.0.1:4201,http://localhost:4201")
    # TrustedHostMiddleware: E2E hits http://127.0.0.1:8001 (Host without port match).
    os.environ.setdefault("ALLOWED_HOSTS", "127.0.0.1,localhost,testserver")

    # Clear cached settings/engine if anything imported them early.
    from app.core.config import get_settings
    from app.db import session as db_session

    get_settings.cache_clear()
    db_session.get_engine.cache_clear()
    db_session.get_session_factory.cache_clear()

    import uvicorn

    print(f"E2E API starting on {args.host}:{args.port} using database {ALLOWED_TEST_DB}")
    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        log_level="warning",
    )


if __name__ == "__main__":
    main()
