from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


def build_engine(url: str, settings: Settings) -> Engine:
    """Create a pooled MySQL engine.

    - pool_pre_ping: transparently replaces connections MySQL has dropped.
    - pool_recycle: retires connections before the server's wait_timeout closes them.
    - init_command: every connection uses UTC, so created_at/updated_at defaults are UTC.
    SQLAlchemy masks the password when rendering the URL (repr, logs), so it stays out of output.
    """
    return create_engine(
        url,
        echo=settings.database_echo,
        connect_args={"init_command": "SET time_zone = '+00:00'"},
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout,
        pool_recycle=settings.database_pool_recycle,
        pool_pre_ping=True,
    )


@lru_cache
def get_engine() -> Engine:
    """Application engine for the development/production database (created lazily)."""
    settings = get_settings()
    return build_engine(settings.database_url.get_secret_value(), settings)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a request-scoped session."""
    with get_session_factory()() as session:
        yield session


def dispose_engine() -> None:
    """Close pooled connections (called on application shutdown)."""
    if get_engine.cache_info().currsize:
        get_engine().dispose()
