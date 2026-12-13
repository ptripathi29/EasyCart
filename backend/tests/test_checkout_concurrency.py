"""Concurrent checkout must not oversell stock.

Uses real commits on easycart_test_db only (`only_test_database`) and cleans up after.
"""

import threading
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import generate_cart_token, hash_cart_token
from app.repositories.cart_repository import CartRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.order import CheckoutRequest
from app.services.checkout_service import (
    CheckoutService,
    InsufficientStockError,
    ProductUnavailableError,
)
from tests.factories import unique

CHECKOUT_REQUEST = CheckoutRequest(
    customer_name="Asha Rao",
    customer_email="asha@example.com",
    customer_phone=None,
    shipping_address_line1="12 MG Road",
    shipping_address_line2=None,
    shipping_city="Bengaluru",
    shipping_state="KA",
    shipping_postal_code="560001",
    shipping_country="India",
)


@pytest.fixture()
def two_carts_one_unit(
    only_test_database: Engine,
) -> Iterator[tuple[Engine, int, str, str]]:
    """Product with stock=1 and two guest carts each holding qty 1 of that product."""
    engine = only_test_database
    token_a = generate_cart_token()
    token_b = generate_cart_token()

    with engine.begin() as conn:
        category_id = conn.execute(
            text("INSERT INTO categories (name, slug) VALUES (:n, :n)"),
            {"n": unique("chk")},
        ).lastrowid
        product_id = conn.execute(
            text(
                "INSERT INTO products (category_id, name, slug, price, stock_quantity) "
                "VALUES (:c, 'Last Unit', :s, :p, 1)"
            ),
            {"c": category_id, "s": unique("chk"), "p": Decimal("99.00")},
        ).lastrowid
        cart_a = conn.execute(
            text("INSERT INTO carts (token_hash) VALUES (:h)"),
            {"h": hash_cart_token(token_a)},
        ).lastrowid
        cart_b = conn.execute(
            text("INSERT INTO carts (token_hash) VALUES (:h)"),
            {"h": hash_cart_token(token_b)},
        ).lastrowid
        for cart_id in (cart_a, cart_b):
            conn.execute(
                text(
                    "INSERT INTO cart_items (cart_id, product_id, quantity) "
                    "VALUES (:c, :p, 1)"
                ),
                {"c": cart_id, "p": product_id},
            )

    yield engine, product_id, token_a, token_b

    with engine.begin() as conn:
        order_ids = list(
            conn.execute(
                text("SELECT DISTINCT order_id FROM order_items WHERE product_id = :p"),
                {"p": product_id},
            ).scalars()
        )
        conn.execute(
            text("DELETE FROM order_items WHERE product_id = :p"),
            {"p": product_id},
        )
        for order_id in order_ids:
            conn.execute(text("DELETE FROM orders WHERE id = :id"), {"id": order_id})
        conn.execute(
            text("DELETE FROM cart_items WHERE product_id = :p"),
            {"p": product_id},
        )
        conn.execute(
            text("DELETE FROM carts WHERE token_hash IN (:a, :b)"),
            {"a": hash_cart_token(token_a), "b": hash_cart_token(token_b)},
        )
        conn.execute(text("DELETE FROM products WHERE id = :id"), {"id": product_id})
        conn.execute(text("DELETE FROM categories WHERE id = :id"), {"id": category_id})


def _session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _checkout_once(
    engine: Engine,
    token: str,
    barrier: threading.Barrier,
    results: list[str],
    errors: list[BaseException],
    index: int,
) -> None:
    barrier.wait()
    session = _session_factory(engine)()
    try:
        service = CheckoutService(
            session,
            CartRepository(session),
            ProductRepository(session),
            OrderRepository(session),
        )
        order = service.checkout(token, CHECKOUT_REQUEST)
        results[index] = order.reference
    except (InsufficientStockError, ProductUnavailableError):
        results[index] = ""
    except Exception as exc:  # noqa: BLE001
        errors.append(exc)
        results[index] = ""
    finally:
        session.close()


def test_concurrent_checkout_only_one_buyer_gets_last_unit(
    two_carts_one_unit: tuple[Engine, int, str, str],
) -> None:
    engine, product_id, token_a, token_b = two_carts_one_unit
    barrier = threading.Barrier(2)
    results = ["", ""]
    errors: list[BaseException] = []

    threads = [
        threading.Thread(
            target=_checkout_once,
            args=(engine, token_a, barrier, results, errors, 0),
        ),
        threading.Thread(
            target=_checkout_once,
            args=(engine, token_b, barrier, results, errors, 1),
        ),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    successes = [ref for ref in results if ref]
    assert len(successes) == 1
    assert results.count("") == 1

    with engine.connect() as conn:
        stock = conn.execute(
            text("SELECT stock_quantity FROM products WHERE id = :id"),
            {"id": product_id},
        ).scalar_one()
        order_count = conn.execute(
            text("SELECT COUNT(*) FROM order_items WHERE product_id = :p"),
            {"p": product_id},
        ).scalar_one()
        remaining_cart_items = conn.execute(
            text("SELECT COUNT(*) FROM cart_items WHERE product_id = :p"),
            {"p": product_id},
        ).scalar_one()

    assert stock == 0
    assert order_count == 1
    # Winner's cart deleted; loser's cart item remains.
    assert remaining_cart_items == 1
