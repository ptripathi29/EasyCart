from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_cart_token
from app.models import Cart, Order, Product
from app.services.cart_service import CART_TOKEN_HEADER
from tests.factories import make_category, make_product, unique

TOKEN_HEADER = CART_TOKEN_HEADER

CHECKOUT_BODY = {
    "customer_name": "Asha Rao",
    "customer_email": "asha@example.com",
    "customer_phone": "+919876543210",
    "shipping_address_line1": "12 MG Road",
    "shipping_address_line2": "Apt 4",
    "shipping_city": "Bengaluru",
    "shipping_state": "KA",
    "shipping_postal_code": "560001",
    "shipping_country": "India",
}


def _new_cart(client: TestClient) -> str:
    response = client.post("/api/v1/cart")
    assert response.status_code == 201
    return response.json()["token"]


def _add_item(client: TestClient, token: str, product_id: int, quantity: int = 1) -> None:
    response = client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product_id, "quantity": quantity},
    )
    assert response.status_code == 200


def test_checkout_happy_path_creates_confirmed_order_and_deletes_cart(
    client: TestClient, db_session: Session
) -> None:
    token = _new_cart(client)
    product = make_product(
        db_session,
        name="Pixel Phone",
        slug=unique("phone"),
        price=Decimal("499.50"),
        stock_quantity=5,
    )
    _add_item(client, token, product.id, quantity=2)

    response = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "confirmed"
    assert body["reference"].startswith("EC-")
    assert "id" not in body
    assert body["total_amount"] == "999.00"
    assert body["total_quantity"] == 2
    assert body["currency"] == "INR"
    assert body["customer_email"] == "asha@example.com"
    assert len(body["items"]) == 1
    assert body["items"][0]["product_name"] == "Pixel Phone"
    assert body["items"][0]["unit_price"] == "499.50"
    assert body["items"][0]["line_total"] == "999.00"
    assert isinstance(body["total_amount"], str)

    db_session.expire_all()
    order = db_session.scalars(
        select(Order).where(Order.reference == body["reference"])
    ).one()
    assert order.status.value == "confirmed"
    assert len(order.items) == 1

    stock = db_session.scalars(select(Product).where(Product.id == product.id)).one()
    assert stock.stock_quantity == 3

    assert db_session.scalars(
        select(Cart).where(Cart.token_hash == hash_cart_token(token))
    ).first() is None

    cart_get = client.get("/api/v1/cart", headers={TOKEN_HEADER: token})
    assert cart_get.status_code == 401


def test_checkout_requires_token(client: TestClient) -> None:
    response = client.post("/api/v1/checkout", json=CHECKOUT_BODY)
    assert response.status_code == 401
    assert response.json()["detail"] == "Cart token required"


def test_checkout_rejects_invalid_token(client: TestClient) -> None:
    response = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: "not-a-real-token"},
        json=CHECKOUT_BODY,
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid cart token"


def test_checkout_rejects_empty_cart(client: TestClient, db_session: Session) -> None:
    token = _new_cart(client)
    make_product(db_session)  # catalog noise

    response = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Cart is empty"
    assert db_session.scalars(select(Order)).all() == []


def test_checkout_rejects_inactive_product(
    client: TestClient, db_session: Session
) -> None:
    token = _new_cart(client)
    product = make_product(db_session, stock_quantity=5)
    _add_item(client, token, product.id, 1)
    product.is_active = False
    db_session.flush()
    db_session.commit()

    response = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Product unavailable"
    db_session.refresh(product)
    assert product.stock_quantity == 5
    assert db_session.scalars(select(Order)).all() == []


def test_checkout_rejects_inactive_category(
    client: TestClient, db_session: Session
) -> None:
    token = _new_cart(client)
    category = make_category(db_session)
    product = make_product(db_session, category, stock_quantity=5)
    _add_item(client, token, product.id, 1)
    category.is_active = False
    db_session.flush()
    db_session.commit()

    response = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Product unavailable"


def test_checkout_rejects_insufficient_stock(
    client: TestClient, db_session: Session
) -> None:
    token = _new_cart(client)
    product = make_product(db_session, stock_quantity=2, price=Decimal("10.00"))
    _add_item(client, token, product.id, 2)
    product.stock_quantity = 1
    db_session.flush()
    # Persist the stock drop past the next checkout rollback (test session uses savepoints).
    db_session.commit()

    response = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )

    assert response.status_code == 409
    assert "Insufficient stock" in response.json()["detail"]
    db_session.refresh(product)
    assert product.stock_quantity == 1
    assert db_session.scalars(select(Order)).all() == []
    assert (
        db_session.scalars(
            select(Cart).where(Cart.token_hash == hash_cart_token(token))
        ).first()
        is not None
    )


def test_checkout_validation_errors(client: TestClient) -> None:
    token = _new_cart(client)
    bad_email = {**CHECKOUT_BODY, "customer_email": "not-an-email"}
    missing_city = {**CHECKOUT_BODY, "shipping_city": ""}

    assert (
        client.post(
            "/api/v1/checkout",
            headers={TOKEN_HEADER: token},
            json=bad_email,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/checkout",
            headers={TOKEN_HEADER: token},
            json=missing_city,
        ).status_code
        == 422
    )


def test_checkout_ignores_client_supplied_prices(
    client: TestClient, db_session: Session
) -> None:
    token = _new_cart(client)
    product = make_product(db_session, price=Decimal("100.00"), stock_quantity=5)
    _add_item(client, token, product.id, 1)

    payload = {
        **CHECKOUT_BODY,
        "total_amount": "0.01",
        "unit_price": "0.01",
        "items": [{"product_id": product.id, "unit_price": "0.01", "quantity": 99}],
    }
    response = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=payload,
    )

    assert response.status_code == 201
    assert response.json()["total_amount"] == "100.00"
    assert response.json()["items"][0]["quantity"] == 1
    assert response.json()["items"][0]["unit_price"] == "100.00"


def test_order_item_keeps_price_snapshot_after_catalog_change(
    client: TestClient, db_session: Session
) -> None:
    token = _new_cart(client)
    product = make_product(
        db_session,
        name="Snapshot Tee",
        price=Decimal("250.00"),
        stock_quantity=5,
    )
    _add_item(client, token, product.id, 1)

    checkout = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )
    assert checkout.status_code == 201
    reference = checkout.json()["reference"]

    product.price = Decimal("999.00")
    product.name = "Renamed Tee"
    db_session.flush()

    order = client.get(f"/api/v1/orders/{reference}")
    assert order.status_code == 200
    assert order.json()["items"][0]["unit_price"] == "250.00"
    assert order.json()["items"][0]["product_name"] == "Snapshot Tee"


def test_double_checkout_same_token_second_fails(
    client: TestClient, db_session: Session
) -> None:
    token = _new_cart(client)
    product = make_product(db_session, stock_quantity=5)
    _add_item(client, token, product.id, 1)

    first = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )
    second = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )

    assert first.status_code == 201
    assert second.status_code == 401
    assert len(db_session.scalars(select(Order)).all()) == 1
