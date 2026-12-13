"""Concurrent cart mutations must serialise on the cart row (SELECT … FOR UPDATE).

These tests COMMIT real rows on easycart_test_db only (via `only_test_database`) and
clean up afterwards. They call CartService directly with separate sessions/connections.
"""

import threading
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import generate_cart_token, hash_cart_token
from app.repositories.cart_repository import CartRepository
from app.repositories.product_repository import ProductRepository
from app.services.cart_service import CartService, InsufficientStockError
from tests.factories import unique


@pytest.fixture()
def committed_cart_product(
    only_test_database: Engine,
) -> Iterator[tuple[Engine, str, int, int]]:
    """Commit a cart + product; yield (engine, token, product_id, stock); clean up after."""
    engine = only_test_database
    token = generate_cart_token()
    stock = 20

    with engine.begin() as conn:
        category_id = conn.execute(
            text("INSERT INTO categories (name, slug) VALUES (:n, :n)"),
            {"n": unique("cartc")},
        ).lastrowid
        product_id = conn.execute(
            text(
                "INSERT INTO products (category_id, name, slug, price, stock_quantity) "
                "VALUES (:c, 'Concurrent Item', :s, :p, :stock)"
            ),
            {
                "c": category_id,
                "s": unique("cartc"),
                "p": Decimal("25.00"),
                "stock": stock,
            },
        ).lastrowid
        cart_id = conn.execute(
            text("INSERT INTO carts (token_hash) VALUES (:h)"),
            {"h": hash_cart_token(token)},
        ).lastrowid

    yield engine, token, product_id, stock

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM cart_items WHERE cart_id = :id"), {"id": cart_id})
        conn.execute(text("DELETE FROM carts WHERE id = :id"), {"id": cart_id})
        conn.execute(text("DELETE FROM products WHERE id = :id"), {"id": product_id})
        conn.execute(text("DELETE FROM categories WHERE id = :id"), {"id": category_id})


def _session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _add_once(
    engine: Engine,
    token: str,
    product_id: int,
    quantity: int,
    barrier: threading.Barrier,
    results: list[bool],
    errors: list[BaseException],
    index: int,
) -> None:
    barrier.wait()
    session = _session_factory(engine)()
    try:
        service = CartService(session, CartRepository(session), ProductRepository(session))
        service.add_item(token, product_id, quantity)
        results[index] = True
    except InsufficientStockError:
        results[index] = False
    except Exception as exc:  # noqa: BLE001 - collect for the parent thread assertion
        results[index] = False
        errors.append(exc)
    finally:
        session.close()


def test_concurrent_adds_on_same_cart_serialise_quantity(
    committed_cart_product: tuple[Engine, str, int, int],
) -> None:
    engine, token, product_id, _stock = committed_cart_product
    workers = 8
    barrier = threading.Barrier(workers)
    results = [False] * workers
    errors: list[BaseException] = []

    threads = [
        threading.Thread(
            target=_add_once,
            args=(engine, token, product_id, 1, barrier, results, errors, index),
        )
        for index in range(workers)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert all(results)

    with engine.connect() as conn:
        quantity = conn.execute(
            text(
                "SELECT quantity FROM cart_items "
                "WHERE cart_id = (SELECT id FROM carts WHERE token_hash = :h) "
                "AND product_id = :p"
            ),
            {"h": hash_cart_token(token), "p": product_id},
        ).scalar_one()
        lines = conn.execute(
            text(
                "SELECT COUNT(*) FROM cart_items "
                "WHERE cart_id = (SELECT id FROM carts WHERE token_hash = :h)"
            ),
            {"h": hash_cart_token(token)},
        ).scalar_one()

    assert quantity == workers
    assert lines == 1


def test_concurrent_adds_cannot_exceed_stock_on_same_cart(
    committed_cart_product: tuple[Engine, str, int, int],
) -> None:
    engine, token, product_id, stock = committed_cart_product
    # Each attempt adds the full stock; after serialisation only the first should succeed.
    workers = 6
    barrier = threading.Barrier(workers)
    results = [False] * workers
    errors: list[BaseException] = []

    threads = [
        threading.Thread(
            target=_add_once,
            args=(engine, token, product_id, stock, barrier, results, errors, index),
        )
        for index in range(workers)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert results.count(True) == 1
    assert results.count(False) == workers - 1

    with engine.connect() as conn:
        quantity = conn.execute(
            text(
                "SELECT quantity FROM cart_items "
                "WHERE cart_id = (SELECT id FROM carts WHERE token_hash = :h) "
                "AND product_id = :p"
            ),
            {"h": hash_cart_token(token), "p": product_id},
        ).scalar_one()

    assert quantity == stock
