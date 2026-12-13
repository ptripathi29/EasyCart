"""Database-level integrity: constraints, foreign keys, cascades, snapshots, money precision.

Every test runs inside a transaction on easycart_test_db that is rolled back afterwards.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.security import generate_cart_token, hash_cart_token
from app.models import Cart, CartItem, Category, Order, OrderItem, OrderStatus, Product
from tests.factories import (
    make_cart,
    make_category,
    make_order,
    make_order_item,
    make_product,
    unique,
)

# MySQL error codes that mean "a constraint rejected this statement". PyMySQL reports CHECK
# violations (3819) as OperationalError rather than IntegrityError, so we match on the code.
CONSTRAINT_ERROR_CODES = {
    1062: "duplicate key (UNIQUE)",
    1451: "parent row is referenced (FOREIGN KEY RESTRICT)",
    1452: "parent row missing (FOREIGN KEY)",
    3819: "CHECK constraint violated",
}


@contextmanager
def rejected_by_database(session: Session) -> Iterator[None]:
    """Expect a constraint in the database to reject the statements run in the block."""
    with pytest.raises(DBAPIError) as caught:
        yield
    session.rollback()  # rolls back to the savepoint only; the test transaction stays usable
    code = caught.value.orig.args[0]
    assert code in CONSTRAINT_ERROR_CODES, f"unexpected database error: {caught.value}"


# --- categories ---------------------------------------------------------------------------


def test_category_name_must_be_unique(db_session: Session) -> None:
    existing = make_category(db_session)

    with rejected_by_database(db_session):
        db_session.add(Category(name=existing.name, slug=unique("other")))
        db_session.flush()


def test_category_slug_must_be_unique(db_session: Session) -> None:
    existing = make_category(db_session)

    with rejected_by_database(db_session):
        db_session.add(Category(name=unique("other"), slug=existing.slug))
        db_session.flush()


# --- products -----------------------------------------------------------------------------


def test_product_defaults(db_session: Session) -> None:
    category = make_category(db_session)
    product = Product(
        category_id=category.id, name="Widget", slug=unique("widget"), price=Decimal("10.00")
    )
    db_session.add(product)
    db_session.flush()
    db_session.refresh(product)

    assert product.stock_quantity == 0
    assert product.is_active is True
    assert category.is_active is True


def test_product_price_cannot_be_negative(db_session: Session) -> None:
    with rejected_by_database(db_session):
        make_product(db_session, price=Decimal("-0.01"))


def test_product_stock_cannot_be_negative(db_session: Session) -> None:
    with rejected_by_database(db_session):
        make_product(db_session, stock_quantity=-1)


def test_product_slug_must_be_unique(db_session: Session) -> None:
    existing = make_product(db_session)

    with rejected_by_database(db_session):
        make_product(db_session, slug=existing.slug)


def test_product_requires_an_existing_category(db_session: Session) -> None:
    with rejected_by_database(db_session):
        db_session.add(
            Product(category_id=999_999_999, name="Orphan", slug=unique("orphan"), price=1)
        )
        db_session.flush()


def test_category_with_products_cannot_be_deleted(db_session: Session) -> None:
    product = make_product(db_session)

    with rejected_by_database(db_session):
        db_session.execute(delete(Category).where(Category.id == product.category_id))


def test_money_round_trips_as_exact_decimal(db_session: Session) -> None:
    product = make_product(db_session, price=Decimal("19999.95"))

    db_session.expire(product)
    price = db_session.scalar(select(Product.price).where(Product.id == product.id))

    assert isinstance(price, Decimal)
    assert price == Decimal("19999.95")
    # Summing in the database stays exact (a float column would give 0.30000000000000004).
    make_product(db_session, price=Decimal("0.10"), slug="sum-a")
    make_product(db_session, price=Decimal("0.20"), slug="sum-b")
    total = db_session.scalar(
        select(func.sum(Product.price)).where(Product.slug.in_(["sum-a", "sum-b"]))
    )
    assert total == Decimal("0.30")


def test_timestamps_are_set_by_the_database_in_utc(db_session: Session) -> None:
    assert db_session.scalar(text("SELECT @@session.time_zone")) == "+00:00"
    product = make_product(db_session)
    db_session.refresh(product)
    utc_now = db_session.scalar(text("SELECT UTC_TIMESTAMP()"))

    assert isinstance(product.created_at, datetime)
    assert abs(utc_now - product.created_at) < timedelta(seconds=5)
    assert abs(utc_now - product.updated_at) < timedelta(seconds=5)


# --- carts and cart items -----------------------------------------------------------------


def test_cart_token_hash_must_be_unique(db_session: Session) -> None:
    cart = make_cart(db_session)

    with rejected_by_database(db_session):
        db_session.add(Cart(token_hash=cart.token_hash))
        db_session.flush()


def test_cart_stores_hash_not_the_raw_token(db_session: Session) -> None:
    token = generate_cart_token()
    cart = Cart(token_hash=hash_cart_token(token))
    db_session.add(cart)
    db_session.flush()

    stored = db_session.scalar(select(Cart.token_hash).where(Cart.id == cart.id))

    assert stored == hash_cart_token(token)
    assert stored != token
    assert db_session.scalar(select(Cart).where(Cart.token_hash == hash_cart_token(token))) is cart


def test_cart_item_is_unique_per_product_per_cart(db_session: Session) -> None:
    cart = make_cart(db_session)
    product = make_product(db_session)
    db_session.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=1))
    db_session.flush()

    with rejected_by_database(db_session):
        db_session.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=2))
        db_session.flush()


@pytest.mark.parametrize("quantity", [0, -1])
def test_cart_item_quantity_must_be_positive(db_session: Session, quantity: int) -> None:
    cart = make_cart(db_session)
    product = make_product(db_session)

    with rejected_by_database(db_session):
        db_session.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=quantity))
        db_session.flush()


def test_deleting_a_cart_removes_its_items_but_not_products(db_session: Session) -> None:
    cart = make_cart(db_session)
    product = make_product(db_session)
    db_session.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=2))
    db_session.flush()

    db_session.execute(delete(Cart).where(Cart.id == cart.id))  # DB-level ON DELETE CASCADE

    assert db_session.scalar(select(func.count()).select_from(CartItem)) == 0
    assert db_session.get(Product, product.id) is not None


def test_product_in_a_cart_cannot_be_deleted(db_session: Session) -> None:
    cart = make_cart(db_session)
    product = make_product(db_session)
    db_session.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=1))
    db_session.flush()

    with rejected_by_database(db_session):
        db_session.execute(delete(Product).where(Product.id == product.id))


# --- orders and order items ---------------------------------------------------------------


def test_order_status_defaults_to_pending(db_session: Session) -> None:
    order = make_order(db_session)
    db_session.refresh(order)

    assert order.status is OrderStatus.PENDING


@pytest.mark.parametrize("status", [s.value for s in OrderStatus])
def test_all_four_statuses_are_accepted(db_session: Session, status: str) -> None:
    order = make_order(db_session)

    db_session.execute(update(Order).where(Order.id == order.id).values(status=status))
    db_session.expire(order)

    assert order.status.value == status


def test_database_rejects_an_unknown_status(db_session: Session) -> None:
    order = make_order(db_session)

    with rejected_by_database(db_session):
        # Raw SQL bypasses the ORM enum validation, so this proves the CHECK constraint works.
        db_session.execute(
            text("UPDATE orders SET status = 'refunded' WHERE id = :id"), {"id": order.id}
        )


def test_order_reference_is_unique_and_case_sensitive(db_session: Session) -> None:
    make_order(db_session, reference="EC-ABCDEFGH")

    make_order(db_session, reference="ec-abcdefgh")  # different case: allowed (ascii_bin)
    with rejected_by_database(db_session):
        make_order(db_session, reference="EC-ABCDEFGH")


def test_order_total_cannot_be_negative(db_session: Session) -> None:
    with rejected_by_database(db_session):
        make_order(db_session, total_amount=Decimal("-1.00"))


def test_order_item_is_unique_per_product_per_order(db_session: Session) -> None:
    order = make_order(db_session)
    product = make_product(db_session)
    make_order_item(db_session, order, product)

    with rejected_by_database(db_session):
        make_order_item(db_session, order, product)


def test_order_item_quantity_and_price_constraints(db_session: Session) -> None:
    order = make_order(db_session)
    product = make_product(db_session)

    with rejected_by_database(db_session):
        make_order_item(db_session, order, product, quantity=0)
    with rejected_by_database(db_session):
        make_order_item(db_session, order, product, unit_price=Decimal("-1.00"))


def test_order_item_keeps_historical_name_and_price(db_session: Session) -> None:
    product = make_product(db_session, name="Original Name", price=Decimal("100.00"))
    order = make_order(db_session, total_amount=Decimal("200.00"))
    item = make_order_item(db_session, order, product, quantity=2)

    # The catalog changes after the sale.
    db_session.execute(
        update(Product)
        .where(Product.id == product.id)
        .values(name="Renamed", price=Decimal("150.00"), is_active=False)
    )
    db_session.expire_all()

    reloaded = db_session.get(OrderItem, item.id)
    assert reloaded.product_name == "Original Name"
    assert reloaded.unit_price == Decimal("100.00")
    assert db_session.get(Order, order.id).total_amount == Decimal("200.00")


def test_deleting_an_order_removes_its_items(db_session: Session) -> None:
    order = make_order(db_session)
    product = make_product(db_session)
    make_order_item(db_session, order, product)

    db_session.execute(delete(Order).where(Order.id == order.id))  # DB-level ON DELETE CASCADE

    assert db_session.scalar(select(func.count()).select_from(OrderItem)) == 0
    assert db_session.get(Product, product.id) is not None


def test_a_product_that_was_ordered_cannot_be_deleted(db_session: Session) -> None:
    order = make_order(db_session)
    product = make_product(db_session)
    make_order_item(db_session, order, product)

    with rejected_by_database(db_session):
        db_session.execute(delete(Product).where(Product.id == product.id))


def test_order_survives_when_the_cart_is_deleted(db_session: Session) -> None:
    cart = make_cart(db_session)
    product = make_product(db_session)
    db_session.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=1))
    order = make_order(db_session, total_amount=product.price)
    make_order_item(db_session, order, product)
    db_session.flush()

    db_session.execute(delete(Cart).where(Cart.id == cart.id))  # cart deleted after checkout

    assert db_session.scalar(select(func.count()).select_from(CartItem)) == 0
    assert db_session.get(Order, order.id) is not None
    assert db_session.scalar(select(func.count()).select_from(OrderItem)) == 1


def test_orm_relationships_navigate_between_tables(db_session: Session) -> None:
    category = make_category(db_session)
    product = make_product(db_session, category=category)
    cart = make_cart(db_session)
    db_session.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=3))
    order = make_order(db_session)
    make_order_item(db_session, order, product, quantity=2)
    db_session.expire_all()

    assert db_session.get(Product, product.id).category.id == category.id
    assert [p.id for p in db_session.get(Category, category.id).products] == [product.id]
    cart_loaded = db_session.get(Cart, cart.id)
    assert [(i.product.id, i.quantity) for i in cart_loaded.items] == [(product.id, 3)]
    order_loaded = db_session.get(Order, order.id)
    assert [(i.product.id, i.quantity) for i in order_loaded.items] == [(product.id, 2)]


def test_helper_does_not_accept_unrelated_database_errors(db_session: Session) -> None:
    """A missing table (error 1146) is not a constraint violation, so the helper must fail."""
    with pytest.raises(AssertionError, match="unexpected database error"):
        with rejected_by_database(db_session):
            db_session.execute(text("SELECT * FROM table_that_does_not_exist"))
