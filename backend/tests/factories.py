"""Small helpers that build valid model instances for database tests."""

import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.security import generate_cart_token, hash_cart_token
from app.models import Cart, Category, Order, OrderItem, OrderStatus, Product


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def make_category(session: Session, **overrides) -> Category:
    name = unique("category")
    values = {"name": name, "slug": name}
    values.update(overrides)
    category = Category(**values)
    session.add(category)
    session.flush()
    return category


def make_product(session: Session, category: Category | None = None, **overrides) -> Product:
    category = category or make_category(session)
    values = {
        "category_id": category.id,
        "name": "Test Product",
        "slug": unique("product"),
        "price": Decimal("499.00"),
        "stock_quantity": 10,
    }
    values.update(overrides)
    product = Product(**values)
    session.add(product)
    session.flush()
    return product


def make_cart_with_token(session: Session) -> tuple[Cart, str]:
    """Create a cart and return ``(cart, raw_token)``. Only the hash is stored."""
    token = generate_cart_token()
    cart = Cart(token_hash=hash_cart_token(token))
    session.add(cart)
    session.flush()
    return cart, token


def make_cart(session: Session) -> Cart:
    cart, _token = make_cart_with_token(session)
    return cart


def make_order(session: Session, **overrides) -> Order:
    values = {
        "reference": unique("EC").upper()[:20],
        "customer_name": "Asha Rao",
        "customer_email": "asha@example.com",
        "shipping_address_line1": "12 MG Road",
        "shipping_city": "Bengaluru",
        "shipping_postal_code": "560001",
        "shipping_country": "India",
        "total_amount": Decimal("0.00"),
    }
    values.update(overrides)
    order = Order(**values)
    session.add(order)
    session.flush()
    return order


def make_order_item(session: Session, order: Order, product: Product, **overrides) -> OrderItem:
    values = {
        "order_id": order.id,
        "product_id": product.id,
        "product_name": product.name,
        "unit_price": product.price,
        "quantity": 1,
    }
    values.update(overrides)
    item = OrderItem(**values)
    session.add(item)
    session.flush()
    return item


__all__ = [
    "OrderStatus",
    "make_cart",
    "make_cart_with_token",
    "make_category",
    "make_order",
    "make_order_item",
    "make_product",
    "unique",
]
