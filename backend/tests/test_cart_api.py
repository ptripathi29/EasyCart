from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.security import hash_cart_token
from app.models import Cart
from app.services.cart_service import CART_TOKEN_HEADER, CART_TTL_DAYS, utc_now
from tests.factories import make_category, make_product, unique

TOKEN_HEADER = CART_TOKEN_HEADER


def _create_cart(client: TestClient) -> tuple[str, dict]:
    response = client.post("/api/v1/cart")
    assert response.status_code == 201
    body = response.json()
    token = body["token"]
    assert token
    assert response.headers.get(TOKEN_HEADER) == token
    assert "token_hash" not in body
    return token, body


def test_create_cart_returns_token_once_and_stores_only_hash(
    client: TestClient, db_session: Session
) -> None:
    token, body = _create_cart(client)

    assert body["items"] == []
    assert body["total_amount"] == "0.00"
    assert body["total_quantity"] == 0
    assert body["currency"] == "INR"

    stored = db_session.scalars(select(Cart).where(Cart.id == body["id"])).one()
    assert stored.token_hash == hash_cart_token(token)
    assert stored.token_hash != token
    assert len(stored.token_hash) == 64


def test_create_or_get_with_valid_token_returns_existing_without_token(
    client: TestClient,
) -> None:
    token, created = _create_cart(client)

    response = client.post("/api/v1/cart", headers={TOKEN_HEADER: token})

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created["id"]
    assert "token" not in body


def test_create_or_get_with_invalid_token_returns_404(client: TestClient) -> None:
    response = client.post("/api/v1/cart", headers={TOKEN_HEADER: "not-a-real-token"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Invalid cart token"


def test_get_cart_requires_token(client: TestClient) -> None:
    response = client.get("/api/v1/cart")

    assert response.status_code == 401
    assert response.json()["detail"] == "Cart token required"


def test_get_cart_with_valid_token(client: TestClient) -> None:
    token, created = _create_cart(client)

    response = client.get("/api/v1/cart", headers={TOKEN_HEADER: token})

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert "token" not in response.json()


def test_add_item_creates_line_with_decimal_totals(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    product = make_product(
        db_session,
        name="Phone",
        slug=unique("phone"),
        price=Decimal("499.50"),
        stock_quantity=5,
    )

    response = client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 2},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_quantity"] == 2
    assert body["total_amount"] == "999.00"
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert item["product_id"] == product.id
    assert item["quantity"] == 2
    assert item["unit_price"] == "499.50"
    assert item["line_total"] == "999.00"
    assert isinstance(item["unit_price"], str)
    assert isinstance(item["line_total"], str)
    assert isinstance(body["total_amount"], str)
    assert item["product"]["slug"] == product.slug
    assert item["product"]["stock_quantity"] == 5
    assert item["product"]["is_available"] is True
    assert "price" not in response.json()  # clients never submit/receive a cart-level price field


def test_add_item_increases_existing_line(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    product = make_product(db_session, stock_quantity=10, price=Decimal("100.00"))

    client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 2},
    )
    response = client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 3},
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["quantity"] == 5
    assert body["total_amount"] == "500.00"


def test_add_item_rejects_insufficient_stock(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    product = make_product(db_session, stock_quantity=2, price=Decimal("10.00"))

    client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 2},
    )
    response = client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 1},
    )

    assert response.status_code == 409
    assert "Insufficient stock" in response.json()["detail"]

    cart = client.get("/api/v1/cart", headers={TOKEN_HEADER: token}).json()
    assert cart["items"][0]["quantity"] == 2


def test_add_item_rejects_inactive_or_missing_product(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    inactive = make_product(db_session, is_active=False, stock_quantity=5)

    missing = client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": 999999, "quantity": 1},
    )
    assert missing.status_code == 404

    inactive_response = client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": inactive.id, "quantity": 1},
    )
    assert inactive_response.status_code == 404


def test_add_item_rejects_product_in_inactive_category(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    category = make_category(db_session, is_active=False)
    product = make_product(db_session, category, stock_quantity=5)

    response = client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 1},
    )

    assert response.status_code == 404


def test_patch_item_sets_quantity(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    product = make_product(db_session, stock_quantity=10, price=Decimal("50.00"))
    client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 1},
    )

    response = client.patch(
        f"/api/v1/cart/items/{product.id}",
        headers={TOKEN_HEADER: token},
        json={"quantity": 4},
    )

    assert response.status_code == 200
    assert response.json()["items"][0]["quantity"] == 4
    assert response.json()["total_amount"] == "200.00"


def test_patch_item_rejects_over_stock_and_zero(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    product = make_product(db_session, stock_quantity=3)
    client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 1},
    )

    over = client.patch(
        f"/api/v1/cart/items/{product.id}",
        headers={TOKEN_HEADER: token},
        json={"quantity": 4},
    )
    assert over.status_code == 409

    zero = client.patch(
        f"/api/v1/cart/items/{product.id}",
        headers={TOKEN_HEADER: token},
        json={"quantity": 0},
    )
    assert zero.status_code == 422


def test_patch_missing_item_returns_404(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    product = make_product(db_session)

    response = client.patch(
        f"/api/v1/cart/items/{product.id}",
        headers={TOKEN_HEADER: token},
        json={"quantity": 1},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Cart item not found"


def test_delete_item_removes_one_line(
    client: TestClient, db_session: Session
) -> None:
    token, _ = _create_cart(client)
    first = make_product(db_session, slug=unique("a"), price=Decimal("10.00"))
    second = make_product(db_session, slug=unique("b"), price=Decimal("20.00"))
    for product in (first, second):
        client.post(
            "/api/v1/cart/items",
            headers={TOKEN_HEADER: token},
            json={"product_id": product.id, "quantity": 1},
        )

    response = client.delete(
        f"/api/v1/cart/items/{first.id}",
        headers={TOKEN_HEADER: token},
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["product_id"] == second.id
    assert body["total_amount"] == "20.00"


def test_clear_cart_removes_items_but_keeps_token(
    client: TestClient, db_session: Session
) -> None:
    token, created = _create_cart(client)
    product = make_product(db_session)
    client.post(
        "/api/v1/cart/items",
        headers={TOKEN_HEADER: token},
        json={"product_id": product.id, "quantity": 2},
    )

    response = client.delete("/api/v1/cart", headers={TOKEN_HEADER: token})

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["items"] == []
    assert response.json()["total_amount"] == "0.00"

    again = client.get("/api/v1/cart", headers={TOKEN_HEADER: token})
    assert again.status_code == 200
    assert again.json()["items"] == []


def test_expired_cart_is_rejected(
    client: TestClient, db_session: Session
) -> None:
    token, created = _create_cart(client)
    expired_at = utc_now() - timedelta(days=CART_TTL_DAYS + 1)
    db_session.execute(
        text("UPDATE carts SET updated_at = :ts WHERE id = :id"),
        {"ts": expired_at, "id": created["id"]},
    )
    db_session.flush()

    get_response = client.get("/api/v1/cart", headers={TOKEN_HEADER: token})
    assert get_response.status_code == 401
    assert get_response.json()["detail"] == "Invalid cart token"

    post_response = client.post("/api/v1/cart", headers={TOKEN_HEADER: token})
    assert post_response.status_code == 404


def test_add_item_validation_errors(client: TestClient) -> None:
    token, _ = _create_cart(client)

    assert (
        client.post(
            "/api/v1/cart/items",
            headers={TOKEN_HEADER: token},
            json={"product_id": 0, "quantity": 1},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/cart/items",
            headers={TOKEN_HEADER: token},
            json={"product_id": 1, "quantity": 0},
        ).status_code
        == 422
    )


def test_mutations_require_token(client: TestClient, db_session: Session) -> None:
    product = make_product(db_session)

    assert (
        client.post(
            "/api/v1/cart/items",
            json={"product_id": product.id, "quantity": 1},
        ).status_code
        == 401
    )
    assert (
        client.patch(
            f"/api/v1/cart/items/{product.id}",
            json={"quantity": 1},
        ).status_code
        == 401
    )
    assert client.delete(f"/api/v1/cart/items/{product.id}").status_code == 401
    assert client.delete("/api/v1/cart").status_code == 401


def test_get_cart_is_read_only_for_expiry_window(
    client: TestClient, db_session: Session
) -> None:
    """GET must not commit or refresh updated_at (read-only)."""
    token, created = _create_cart(client)
    # Fixed second-precision stamp so MySQL DATETIME comparison is exact.
    stamped = (utc_now() - timedelta(days=1)).replace(microsecond=0)
    db_session.execute(
        text("UPDATE carts SET updated_at = :ts WHERE id = :id"),
        {"ts": stamped, "id": created["id"]},
    )
    db_session.flush()

    before = db_session.execute(
        text("SELECT updated_at FROM carts WHERE id = :id"),
        {"id": created["id"]},
    ).scalar_one()

    client.get("/api/v1/cart", headers={TOKEN_HEADER: token})

    after = db_session.execute(
        text("SELECT updated_at FROM carts WHERE id = :id"),
        {"id": created["id"]},
    ).scalar_one()
    assert after == before
    assert after != utc_now().replace(microsecond=0)  # not refreshed to "now"
