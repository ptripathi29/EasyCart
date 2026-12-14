"""
Isolated E2E database helpers for EasyCart browser tests.

Safety:
- Connects ONLY via TEST_DATABASE_URL.
- Refuses to run unless the database name is exactly ``easycart_test_db``.
- Never reads or writes ``easycart_db`` (development).
"""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import delete, make_url, select, text
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.session import build_engine  # noqa: E402
from app.models import Cart, CartItem, Category, Order, OrderItem, Product  # noqa: E402

ALLOWED_TEST_DB = "easycart_test_db"
FORBIDDEN_DEV_DB = "easycart_db"

# Stable catalogue used by Playwright specs (slugs must stay in sync with e2e helpers).
E2E_ELECTRONICS = ("E2E Electronics", "e2e-electronics")
E2E_GROCERY = ("E2E Grocery", "e2e-grocery")

E2E_PIXEL = {
    "name": "E2E Pixel Phone",
    "slug": "e2e-pixel-phone",
    "price": Decimal("499.00"),
    "stock_quantity": 10,
    "description": "E2E catalogue phone",
}
E2E_RICE = {
    "name": "E2E Organic Rice",
    "slug": "e2e-organic-rice",
    "price": Decimal("120.00"),
    "stock_quantity": 25,
    "description": "E2E catalogue rice",
}
E2E_OUT = {
    "name": "E2E Out Of Stock",
    "slug": "e2e-out-of-stock",
    "price": Decimal("50.00"),
    "stock_quantity": 0,
    "description": "E2E out-of-stock product",
}
E2E_LOW = {
    "name": "E2E Low Stock",
    "slug": "e2e-low-stock",
    "price": Decimal("75.00"),
    "stock_quantity": 1,
    "description": "E2E low-stock product for conflict tests",
}


def _require_test_database_url() -> str:
    settings = get_settings()
    if settings.test_database_url is None:
        raise SystemExit(
            "TEST_DATABASE_URL is not set. E2E refuses to guess a database URL."
        )
    test_url = settings.test_database_url.get_secret_value()
    test_name = make_url(test_url).database or ""
    dev_name = make_url(settings.database_url.get_secret_value()).database or ""

    if test_name != ALLOWED_TEST_DB:
        raise SystemExit(
            f"Refusing E2E DB work: TEST_DATABASE_URL database is {test_name!r}, "
            f"expected {ALLOWED_TEST_DB!r}."
        )
    if test_name == FORBIDDEN_DEV_DB or test_name == dev_name:
        raise SystemExit(
            "Refusing E2E DB work: test URL must not point at the development database."
        )
    if FORBIDDEN_DEV_DB in (test_name,):
        raise SystemExit("Refusing E2E DB work against easycart_db.")
    return test_url


def _engine():
    return build_engine(_require_test_database_url(), get_settings())


def _alembic_config(connection) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.attributes["connection"] = connection
    return config


def migrate() -> None:
    engine = _engine()
    with engine.begin() as connection:
        command.upgrade(_alembic_config(connection), "head")
    engine.dispose()
    print(f"Migrated {ALLOWED_TEST_DB} to head.")


def _wipe_catalogue(session: Session) -> None:
    # Child tables first. Never touches easycart_db.
    session.execute(delete(CartItem))
    session.execute(delete(Cart))
    session.execute(delete(OrderItem))
    session.execute(delete(Order))
    session.execute(delete(Product))
    session.execute(delete(Category))
    session.flush()


def seed() -> None:
    engine = _engine()
    with Session(engine) as session:
        # Belt-and-braces: confirm the live connection database name.
        live_db = session.execute(text("SELECT DATABASE()")).scalar()
        if live_db != ALLOWED_TEST_DB:
            raise SystemExit(
                f"Refusing seed: connected to {live_db!r}, expected {ALLOWED_TEST_DB!r}."
            )

        _wipe_catalogue(session)

        electronics = Category(name=E2E_ELECTRONICS[0], slug=E2E_ELECTRONICS[1])
        grocery = Category(name=E2E_GROCERY[0], slug=E2E_GROCERY[1])
        session.add_all([electronics, grocery])
        session.flush()

        # Fillers first so "latest arrivals" (created_at DESC) still surfaces the named products.
        for index in range(1, 14):
            session.add(
                Product(
                    category_id=electronics.id,
                    name=f"E2E Page Item {index:02d}",
                    slug=f"e2e-page-item-{index:02d}",
                    price=Decimal(f"{10 + index}.00"),
                    stock_quantity=5,
                    description="Pagination filler",
                )
            )
        session.flush()

        session.add(Product(category_id=electronics.id, **E2E_PIXEL))
        session.add(Product(category_id=grocery.id, **E2E_RICE))
        session.add(Product(category_id=electronics.id, **E2E_OUT))
        session.add(Product(category_id=electronics.id, **E2E_LOW))

        session.commit()
    engine.dispose()
    print(f"Seeded E2E catalogue in {ALLOWED_TEST_DB}.")


def set_stock(slug: str, quantity: int) -> None:
    if quantity < 0:
        raise SystemExit("stock quantity must be >= 0")
    engine = _engine()
    with Session(engine) as session:
        live_db = session.execute(text("SELECT DATABASE()")).scalar()
        if live_db != ALLOWED_TEST_DB:
            raise SystemExit(
                f"Refusing set-stock: connected to {live_db!r}, expected {ALLOWED_TEST_DB!r}."
            )
        product = session.scalar(select(Product).where(Product.slug == slug))
        if product is None:
            raise SystemExit(f"Product slug not found: {slug}")
        product.stock_quantity = quantity
        session.commit()
    engine.dispose()
    print(f"Set {slug} stock_quantity={quantity} on {ALLOWED_TEST_DB}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="EasyCart E2E database helpers")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("migrate", help="Alembic upgrade head on easycart_test_db only")
    sub.add_parser("seed", help="Wipe and seed E2E catalogue on easycart_test_db only")

    stock = sub.add_parser("set-stock", help="Update stock for a product slug on test DB")
    stock.add_argument("slug")
    stock.add_argument("quantity", type=int)

    args = parser.parse_args()
    if args.command == "migrate":
        migrate()
    elif args.command == "seed":
        seed()
    elif args.command == "set-stock":
        set_stock(args.slug, args.quantity)
    else:
        raise SystemExit(f"Unknown command: {args.command}")


if __name__ == "__main__":
    main()
