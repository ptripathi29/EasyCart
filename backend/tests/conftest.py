from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, make_url
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import build_engine, get_db
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _test_database_url() -> str:
    settings = get_settings()
    if settings.test_database_url is None:
        pytest.fail(
            "TEST_DATABASE_URL is not set. Add it to backend/.env "
            "(see backend/.env.example); tests must use easycart_test_db."
        )
    test_url = settings.test_database_url.get_secret_value()

    # Safety guard: never run tests against the development database.
    test_db = make_url(test_url).database or ""
    dev_db = make_url(settings.database_url.get_secret_value()).database
    if test_db == dev_db or "test" not in test_db.lower():
        pytest.fail(
            "Refusing to run tests: TEST_DATABASE_URL must point to a database whose name "
            "contains 'test' and differs from DATABASE_URL's database."
        )
    return test_url


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Engine for easycart_test_db, migrated to the latest Alembic revision once per session."""
    test_engine = build_engine(_test_database_url(), get_settings())

    alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    with test_engine.begin() as connection:
        alembic_config.attributes["connection"] = connection
        command.upgrade(alembic_config, "head")

    yield test_engine
    test_engine.dispose()


@pytest.fixture()
def db_session(engine: Engine) -> Iterator[Session]:
    """Session wrapped in an outer transaction that is rolled back after every test."""
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(
            bind=connection,
            autoflush=False,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture()
def client(db_session: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    # No `with` block: the lifespan is skipped. The development database is never touched.
    yield TestClient(app)
    app.dependency_overrides.clear()
