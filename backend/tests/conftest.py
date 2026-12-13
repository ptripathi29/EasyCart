from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, make_url
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import build_engine, get_db
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Destructive tests (migration up/down cycles, concurrency tests that commit rows) may only
# ever run against this exact database. They refuse to run anywhere else.
TEST_DATABASE_NAME = "easycart_test_db"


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


def _alembic_config(connection: Connection) -> Config:
    """Alembic config bound to an explicit connection.

    migrations/env.py uses this connection instead of DATABASE_URL, so migrations run from
    tests can never reach the development database.
    """
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.attributes["connection"] = connection
    return config


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Engine for easycart_test_db, migrated to the latest Alembic revision once per session."""
    test_engine = build_engine(_test_database_url(), get_settings())

    with test_engine.begin() as connection:
        command.upgrade(_alembic_config(connection), "head")

    yield test_engine
    test_engine.dispose()


@pytest.fixture(scope="session")
def only_test_database(engine: Engine) -> Engine:
    """The engine, after asserting it targets exactly easycart_test_db (for destructive tests)."""
    dev_db = make_url(get_settings().database_url.get_secret_value()).database
    if engine.url.database != TEST_DATABASE_NAME or engine.url.database == dev_db:
        pytest.fail(
            f"Destructive test refused: connected to {engine.url.database!r}, "
            f"only {TEST_DATABASE_NAME!r} is allowed."
        )
    return engine


@pytest.fixture(scope="session")
def run_alembic(only_test_database: Engine) -> Callable[..., None]:
    """Run an Alembic command (e.g. run_alembic(command.downgrade, "base")) on the test DB only."""

    def _run(alembic_command: Callable[..., None], *args: str) -> None:
        with only_test_database.begin() as connection:
            alembic_command(_alembic_config(connection), *args)

    return _run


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
