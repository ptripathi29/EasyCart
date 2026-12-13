"""Concurrent checkout: stock can never be oversold.

These tests COMMIT real rows and use several simultaneous connections, so they only run on
easycart_test_db (enforced by the `only_test_database` fixture) and clean up after themselves.
They exercise the row-locking pattern the checkout service will use:

    BEGIN
    SELECT stock_quantity FROM products WHERE id = :id FOR UPDATE      -- lock the row
    UPDATE products SET stock_quantity = stock_quantity - :qty
        WHERE id = :id AND stock_quantity >= :qty                      -- guarded decrement
    COMMIT
"""

import threading
from collections.abc import Callable, Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from tests.factories import unique

CHECK_CONSTRAINT_VIOLATED = 3819  # MySQL error code (PyMySQL raises it as OperationalError)


@pytest.fixture()
def committed_product(only_test_database: Engine) -> Iterator[Callable[[int], int]]:
    """Factory that commits a product with the given stock; removes everything afterwards."""
    engine = only_test_database
    created: list[tuple[int, int]] = []  # (product_id, category_id)

    def _create(stock: int) -> int:
        with engine.begin() as conn:
            category_id = conn.execute(
                text("INSERT INTO categories (name, slug) VALUES (:n, :n)"), {"n": unique("conc")}
            ).lastrowid
            product_id = conn.execute(
                text(
                    "INSERT INTO products (category_id, name, slug, price, stock_quantity) "
                    "VALUES (:c, 'Last Unit', :s, :p, :stock)"
                ),
                {"c": category_id, "s": unique("conc"), "p": Decimal("999.00"), "stock": stock},
            ).lastrowid
        created.append((product_id, category_id))
        return product_id

    yield _create

    with engine.begin() as conn:
        for product_id, category_id in created:
            conn.execute(text("DELETE FROM products WHERE id = :id"), {"id": product_id})
            conn.execute(text("DELETE FROM categories WHERE id = :id"), {"id": category_id})


def _try_to_buy(engine: Engine, product_id: int, quantity: int, barrier: threading.Barrier) -> bool:
    """One checkout attempt in its own transaction. Returns True if the purchase succeeded."""
    barrier.wait()  # start all attempts at the same moment
    with engine.connect() as conn, conn.begin():
        stock = conn.execute(
            text("SELECT stock_quantity FROM products WHERE id = :id FOR UPDATE"),
            {"id": product_id},
        ).scalar_one()
        if stock < quantity:
            return False
        result = conn.execute(
            text(
                "UPDATE products SET stock_quantity = stock_quantity - :q "
                "WHERE id = :id AND stock_quantity >= :q"
            ),
            {"q": quantity, "id": product_id},
        )
        return result.rowcount == 1


def _stock(engine: Engine, product_id: int) -> int:
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT stock_quantity FROM products WHERE id = :id"), {"id": product_id}
        ).scalar_one()


@pytest.mark.parametrize(
    ("stock", "buyers", "quantity", "expected_successes"),
    [
        (1, 8, 1, 1),  # the last unit: exactly one buyer wins
        (5, 12, 1, 5),  # demand exceeds stock: exactly 'stock' buyers win, stock ends at 0
        (10, 6, 2, 5),  # multi-unit orders: 5 x 2 = 10, the sixth buyer is refused
    ],
)
def test_concurrent_checkouts_never_oversell(
    only_test_database: Engine,
    committed_product,
    stock: int,
    buyers: int,
    quantity: int,
    expected_successes: int,
) -> None:
    engine = only_test_database
    product_id = committed_product(stock)
    barrier = threading.Barrier(buyers)
    results: list[bool] = []
    errors: list[BaseException] = []
    lock = threading.Lock()

    def worker() -> None:
        try:
            outcome = _try_to_buy(engine, product_id, quantity, barrier)
            with lock:
                results.append(outcome)
        except BaseException as exc:  # noqa: BLE001 - surface any thread failure in the test
            with lock:
                errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(buyers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert not errors, errors
    assert len(results) == buyers
    assert sum(results) == expected_successes
    assert _stock(engine, product_id) == stock - expected_successes * quantity
    assert _stock(engine, product_id) >= 0


def test_check_constraint_is_the_last_line_of_defence(
    only_test_database: Engine, committed_product
) -> None:
    """Even a buggy, unguarded decrement cannot push stock below zero."""
    engine = only_test_database
    product_id = committed_product(1)

    with pytest.raises(DBAPIError) as caught, engine.begin() as conn:
        conn.execute(
            text("UPDATE products SET stock_quantity = stock_quantity - 5 WHERE id = :id"),
            {"id": product_id},
        )

    assert caught.value.orig.args[0] == CHECK_CONSTRAINT_VIOLATED
    assert _stock(engine, product_id) == 1  # the failed transaction rolled back completely


def test_failed_checkout_rolls_back_everything(
    only_test_database: Engine, committed_product
) -> None:
    """Stock decrement and order insert are one transaction: an error later undoes both."""
    engine = only_test_database
    product_id = committed_product(3)

    with pytest.raises(DBAPIError) as caught, engine.begin() as conn:
        conn.execute(
            text("UPDATE products SET stock_quantity = stock_quantity - 2 WHERE id = :id"),
            {"id": product_id},
        )
        # Invalid status violates ck_orders_status_valid, aborting the whole transaction.
        conn.execute(
            text(
                "INSERT INTO orders (reference, status, customer_name, customer_email, "
                "shipping_address_line1, shipping_city, shipping_postal_code, shipping_country, "
                "total_amount) VALUES (:r, 'bogus', 'A', 'a@example.com', 'x', 'y', 'z', 'IN', 1)"
            ),
            {"r": unique("EC")[:20]},
        )

    assert caught.value.orig.args[0] == CHECK_CONSTRAINT_VIOLATED
    assert _stock(engine, product_id) == 3
