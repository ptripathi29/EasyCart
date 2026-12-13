"""Schema and migration tests.

These tests run Alembic upgrades AND downgrades, so they are guarded: the `run_alembic` fixture
only works on easycart_test_db and the development database is never touched.
"""

from collections.abc import Callable

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect
from sqlalchemy.dialects import mysql

from tests.conftest import BACKEND_DIR

APP_TABLES = {"categories", "products", "carts", "cart_items", "orders", "order_items"}

EXPECTED_FOREIGN_KEYS = {
    "products": {
        "fk_products_category_id_categories": (["category_id"], "categories", "RESTRICT"),
    },
    "cart_items": {
        "fk_cart_items_cart_id_carts": (["cart_id"], "carts", "CASCADE"),
        "fk_cart_items_product_id_products": (["product_id"], "products", "RESTRICT"),
    },
    "order_items": {
        "fk_order_items_order_id_orders": (["order_id"], "orders", "CASCADE"),
        "fk_order_items_product_id_products": (["product_id"], "products", "RESTRICT"),
    },
}

# index name -> (columns, unique). Primary keys are listed separately.
EXPECTED_INDEXES = {
    "categories": {
        "uq_categories_name": (["name"], True),
        "uq_categories_slug": (["slug"], True),
    },
    "products": {
        "uq_products_slug": (["slug"], True),
        "ix_products_category_id_is_active": (["category_id", "is_active"], False),
        "ix_products_is_active_created_at": (["is_active", "created_at"], False),
        "ix_products_name": (["name"], False),
    },
    "carts": {
        "uq_carts_token_hash": (["token_hash"], True),
        "ix_carts_updated_at": (["updated_at"], False),
    },
    "cart_items": {
        "uq_cart_items_cart_id_product_id": (["cart_id", "product_id"], True),
        "ix_cart_items_product_id": (["product_id"], False),
    },
    "orders": {
        "uq_orders_reference": (["reference"], True),
        "ix_orders_status_created_at": (["status", "created_at"], False),
        "ix_orders_customer_email": (["customer_email"], False),
        "ix_orders_created_at": (["created_at"], False),
    },
    "order_items": {
        "uq_order_items_order_id_product_id": (["order_id", "product_id"], True),
        "ix_order_items_product_id": (["product_id"], False),
    },
}

EXPECTED_CHECKS = {
    "products": {"ck_products_price_non_negative", "ck_products_stock_quantity_non_negative"},
    "cart_items": {"ck_cart_items_quantity_positive"},
    "orders": {"ck_orders_status_valid", "ck_orders_total_amount_non_negative"},
    "order_items": {"ck_order_items_quantity_positive", "ck_order_items_unit_price_non_negative"},
}


def _table_names(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def test_all_six_tables_exist(engine: Engine) -> None:
    assert APP_TABLES <= _table_names(engine)


def test_primary_keys_are_unsigned_bigint(engine: Engine) -> None:
    inspector = inspect(engine)
    for table in APP_TABLES:
        assert inspector.get_pk_constraint(table)["constrained_columns"] == ["id"], table
        id_column = next(c for c in inspector.get_columns(table) if c["name"] == "id")
        assert isinstance(id_column["type"], mysql.BIGINT), table
        assert id_column["type"].unsigned, table
        assert id_column["autoincrement"], table


def test_foreign_keys_and_delete_rules(engine: Engine) -> None:
    inspector = inspect(engine)
    for table in APP_TABLES:
        actual = {
            fk["name"]: (
                fk["constrained_columns"],
                fk["referred_table"],
                fk["options"].get("ondelete"),
            )
            for fk in inspector.get_foreign_keys(table)
        }
        assert actual == EXPECTED_FOREIGN_KEYS.get(table, {}), table


def test_orders_and_carts_are_independent(engine: Engine) -> None:
    """An order must not reference a cart (the cart is deleted after checkout)."""
    inspector = inspect(engine)
    assert inspector.get_foreign_keys("orders") == []
    assert inspector.get_foreign_keys("carts") == []


def test_indexes_match_design_with_no_redundant_indexes(engine: Engine) -> None:
    inspector = inspect(engine)
    for table in APP_TABLES:
        actual = {
            index["name"]: (index["column_names"], bool(index["unique"]))
            for index in inspector.get_indexes(table)
        }
        assert actual == EXPECTED_INDEXES[table], table


def test_check_constraints_exist(engine: Engine) -> None:
    inspector = inspect(engine)
    for table in APP_TABLES:
        names = {c["name"] for c in inspector.get_check_constraints(table)}
        assert names == EXPECTED_CHECKS.get(table, set()), table


def test_money_columns_are_exact_decimals(engine: Engine) -> None:
    inspector = inspect(engine)
    expected = {
        ("products", "price"): (10, 2),
        ("order_items", "unit_price"): (10, 2),
        ("orders", "total_amount"): (12, 2),
    }
    for (table, column_name), (precision, scale) in expected.items():
        column = next(c for c in inspector.get_columns(table) if c["name"] == column_name)
        assert isinstance(column["type"], mysql.DECIMAL | mysql.NUMERIC), (table, column_name)
        assert (column["type"].precision, column["type"].scale) == (precision, scale)
        assert column["nullable"] is False


def test_cart_stores_only_a_token_hash(engine: Engine) -> None:
    columns = {c["name"]: c for c in inspect(engine).get_columns("carts")}

    assert "token" not in columns
    assert columns["token_hash"]["type"].length == 64
    assert columns["token_hash"]["nullable"] is False


def test_models_match_migrations(engine: Engine, run_alembic: Callable[..., None]) -> None:
    """`alembic check` fails if the ORM models and the migrations have drifted apart."""
    run_alembic(command.check)


def test_migrations_are_separate_reversible_steps(
    run_alembic: Callable[..., None], engine: Engine
) -> None:
    """Walk 0001 -> 0002 -> 0003 -> 0004 and all the way back down, on easycart_test_db only."""
    try:
        run_alembic(command.downgrade, "base")
        assert _table_names(engine) <= {"alembic_version"}

        run_alembic(command.upgrade, "0002")
        assert _table_names(engine) - {"alembic_version"} == {"categories", "products"}

        run_alembic(command.upgrade, "0003")
        assert _table_names(engine) - {"alembic_version"} == {
            "categories",
            "products",
            "carts",
            "cart_items",
        }

        run_alembic(command.upgrade, "0004")
        assert _table_names(engine) - {"alembic_version"} == APP_TABLES

        # One step back: 0004 removes only the order tables.
        run_alembic(command.downgrade, "0003")
        assert _table_names(engine) - {"alembic_version"} == APP_TABLES - {
            "orders",
            "order_items",
        }
    finally:
        # Always leave the test database fully migrated for the rest of the test run.
        run_alembic(command.upgrade, "head")

    assert APP_TABLES <= _table_names(engine)


def test_migration_history_is_a_single_linear_chain() -> None:
    """Pure file inspection: no database is touched."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    script = ScriptDirectory.from_config(config)

    chain = [rev.revision for rev in script.walk_revisions(base="base", head="head")][::-1]

    assert chain == ["0001", "0002", "0003", "0004"]
    assert script.get_heads() == ["0004"]
