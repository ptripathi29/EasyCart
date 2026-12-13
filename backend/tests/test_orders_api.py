from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.cart_service import CART_TOKEN_HEADER
from tests.factories import make_order, make_order_item, make_product
from tests.test_checkout_api import CHECKOUT_BODY, _add_item, _new_cart

TOKEN_HEADER = CART_TOKEN_HEADER


def test_get_order_by_reference(client: TestClient, db_session: Session) -> None:
    token = _new_cart(client)
    product = make_product(db_session, price=Decimal("75.00"), stock_quantity=3)
    _add_item(client, token, product.id, 2)

    checkout = client.post(
        "/api/v1/checkout",
        headers={TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )
    assert checkout.status_code == 201
    reference = checkout.json()["reference"]

    response = client.get(f"/api/v1/orders/{reference}")

    assert response.status_code == 200
    body = response.json()
    assert body["reference"] == reference
    assert body["status"] == "confirmed"
    assert body["total_amount"] == "150.00"
    assert body["total_quantity"] == 2
    assert body["currency"] == "INR"
    assert "id" not in body
    assert body["items"][0]["product_id"] == product.id
    assert body["items"][0]["product_name"]
    # Public GET must not expose customer or shipping PII.
    for forbidden in (
        "customer_name",
        "customer_email",
        "customer_phone",
        "shipping_address_line1",
        "shipping_address_line2",
        "shipping_city",
        "shipping_state",
        "shipping_postal_code",
        "shipping_country",
    ):
        assert forbidden not in body

    # Checkout POST contract still includes PII (unchanged).
    assert checkout.json()["customer_email"] == CHECKOUT_BODY["customer_email"]
    assert checkout.json()["customer_name"] == CHECKOUT_BODY["customer_name"]
    assert checkout.json()["shipping_address_line1"] == CHECKOUT_BODY["shipping_address_line1"]


def test_get_order_unknown_reference_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/orders/EC-DOESNOTEXIST")

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_get_order_does_not_use_numeric_id_as_public_key(
    client: TestClient, db_session: Session
) -> None:
    product = make_product(db_session)
    order = make_order(db_session, reference="EC-PUBLICKEY01", total_amount=Decimal("10.00"))
    make_order_item(db_session, order, product, quantity=1, unit_price=Decimal("10.00"))

    by_reference = client.get("/api/v1/orders/EC-PUBLICKEY01")
    by_numeric_id = client.get(f"/api/v1/orders/{order.id}")

    assert by_reference.status_code == 200
    assert by_reference.json()["reference"] == "EC-PUBLICKEY01"
    assert "id" not in by_reference.json()
    # Numeric id is not a valid public reference lookup.
    assert by_numeric_id.status_code == 404
