"""
Idempotent production catalogue seeder for EasyCart.

Inserts the same 5 categories and 20 demo products as scripts/seed_dev_db.py,
but only when a slug is missing. Existing rows are left unchanged.

Safety:
- Refuses to run unless --confirm-production is passed.
- Requires APP_ENV=production.
- Connects only via DATABASE_URL.
- Refuses the local databases easycart_db and easycart_test_db.
- Refuses a DATABASE_URL whose database name matches TEST_DATABASE_URL.
- Checks SELECT DATABASE() against that name inside the write transaction,
  before any insert.
- Never deletes, truncates, or updates existing rows.
- Rolls back the transaction if any check or insert fails.
- Logs the database name and row counts only, never the database URL.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(SCRIPTS_DIR))

import seed_dev_db  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.session import build_engine  # noqa: E402
from app.models import Category, Product  # noqa: E402

DEV_CATEGORIES = seed_dev_db.DEV_CATEGORIES
DEV_PRODUCTS = seed_dev_db.DEV_PRODUCTS

REQUIRED_APP_ENV = "production"
FORBIDDEN_DATABASES = frozenset({"easycart_db", "easycart_test_db"})


class ProductionSeedRefused(Exception):
    """A safety check failed. The message must not contain a database URL."""


@dataclass(slots=True)
class SeedStats:
    categories_created: int = 0
    categories_skipped: int = 0
    products_created: int = 0
    products_skipped: int = 0


def database_name_from_url(url: str) -> str:
    """Return only the database name. Callers must not log ``url``."""
    try:
        parsed = make_url(url)
    except Exception:
        raise ProductionSeedRefused(
            "Refusing production seed: DATABASE_URL could not be parsed."
        ) from None
    return (parsed.database or "").strip()


def ensure_production_target(
    app_env: str,
    database_name: str | None,
    test_database_name: str | None,
) -> str:
    """Validate environment and database name before any connection is used for writes."""
    env = (app_env or "").strip().lower()
    if env != REQUIRED_APP_ENV:
        raise ProductionSeedRefused(
            f"Refusing production seed: APP_ENV is {env!r}, expected {REQUIRED_APP_ENV!r}."
        )

    name = (database_name or "").strip()
    if not name:
        raise ProductionSeedRefused("Refusing production seed: database name is empty.")
    if name in FORBIDDEN_DATABASES:
        raise ProductionSeedRefused(
            f"Refusing production seed: database is {name!r}. "
            "This seeder does not write to the local development or test database."
        )

    test_name = (test_database_name or "").strip()
    if test_name and name == test_name:
        raise ProductionSeedRefused(
            "Refusing production seed: DATABASE_URL points at the same database as TEST_DATABASE_URL."
        )
    return name


def ensure_live_database_name(live_name: object, expected_name: str) -> str:
    """Confirm the open connection is the database named by DATABASE_URL."""
    if isinstance(live_name, bytes):
        live = live_name.decode().strip()
    else:
        live = ("" if live_name is None else str(live_name)).strip()
    if live != expected_name:
        raise ProductionSeedRefused(
            f"Refusing production seed: connected database is {live!r}, "
            f"expected {expected_name!r}."
        )
    return live


def require_production_database_url() -> tuple[str, str]:
    """Return ``(url, database_name)`` only when production checks pass.

    The URL is for the engine only. Do not print it.
    """
    settings = get_settings()
    url = settings.database_url.get_secret_value()
    parsed_name = database_name_from_url(url)
    test_name = None
    if settings.test_database_url is not None:
        test_name = database_name_from_url(settings.test_database_url.get_secret_value())
    database_name = ensure_production_target(settings.app_env, parsed_name, test_name)
    return url, database_name


def insert_missing_catalogue(session: Session) -> SeedStats:
    """Insert categories and products whose slugs are not already present.

    Does not modify existing category, product, cart, order, or customer rows.
    """
    stats = SeedStats()
    category_ids: dict[str, int] = {}

    for spec in DEV_CATEGORIES:
        existing = seed_dev_db.find_category_by_slug(session, spec.slug)
        if existing is not None:
            category_ids[spec.slug] = existing.id
            stats.categories_skipped += 1
            continue
        category = Category(
            name=spec.name,
            slug=spec.slug,
            description=spec.description,
            is_active=True,
        )
        session.add(category)
        session.flush()
        category_ids[spec.slug] = category.id
        stats.categories_created += 1

    for spec in DEV_PRODUCTS:
        if len(spec.image_url) > 500:
            raise RuntimeError(f"image_url exceeds 500 characters for slug {spec.slug!r}")
        existing = seed_dev_db.find_product_by_slug(session, spec.slug)
        if existing is not None:
            stats.products_skipped += 1
            continue
        category_id = category_ids.get(spec.category_slug)
        if category_id is None:
            raise RuntimeError(
                f"Missing category {spec.category_slug!r} for product slug {spec.slug!r}"
            )
        product = Product(
            category_id=category_id,
            name=spec.name,
            slug=spec.slug,
            description=spec.description,
            price=spec.price,
            stock_quantity=spec.stock_quantity,
            image_url=spec.image_url,
            is_active=True,
        )
        session.add(product)
        session.flush()
        stats.products_created += 1

    return stats


def run_seed() -> tuple[SeedStats, str]:
    """Validate the target, then insert missing rows in one transaction."""
    settings = get_settings()
    url, expected_name = require_production_database_url()
    test_name = None
    if settings.test_database_url is not None:
        test_name = database_name_from_url(settings.test_database_url.get_secret_value())

    engine = build_engine(url, settings)
    try:
        with Session(engine) as session:
            with session.begin():
                live_name = session.execute(text("SELECT DATABASE()")).scalar()
                confirmed_name = ensure_live_database_name(live_name, expected_name)
                ensure_production_target(settings.app_env, confirmed_name, test_name)
                stats = insert_missing_catalogue(session)
                return stats, confirmed_name
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Insert missing demo categories and products into the production database. "
            "Existing rows are not deleted or updated."
        )
    )
    parser.add_argument(
        "--confirm-production",
        action="store_true",
        help="Required acknowledgement before writing to the production database.",
    )
    args = parser.parse_args(argv)
    if not args.confirm_production:
        raise SystemExit(
            "Refusing production seed: pass --confirm-production to insert missing catalogue rows."
        )

    try:
        stats, database_name = run_seed()
    except ProductionSeedRefused as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from None
    except Exception:
        print(
            "Production catalogue seed failed. The transaction was rolled back.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None

    print(
        f"Production catalogue seed on {database_name}: "
        f"categories +{stats.categories_created} (skipped {stats.categories_skipped}), "
        f"products +{stats.products_created} (skipped {stats.products_skipped})."
    )


if __name__ == "__main__":
    main()
