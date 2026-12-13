from datetime import datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import make_category, make_product, unique

BASE_TIME = datetime(2026, 1, 1, 12, 0, 0)


def _seed_catalog(db_session: Session) -> dict[str, object]:
    electronics = make_category(db_session, name="Electronics", slug="electronics")
    books = make_category(db_session, name="Books", slug="books")
    inactive_cat = make_category(
        db_session, name="Retired", slug="retired", is_active=False
    )

    phone = make_product(
        db_session,
        electronics,
        name="Pixel Phone",
        slug="pixel-phone",
        price=Decimal("49999.50"),
        stock_quantity=5,
        created_at=BASE_TIME,
        updated_at=BASE_TIME,
    )
    laptop = make_product(
        db_session,
        electronics,
        name="Laptop Pro",
        slug="laptop-pro",
        price=Decimal("89999.00"),
        created_at=BASE_TIME + timedelta(seconds=1),
        updated_at=BASE_TIME + timedelta(seconds=1),
    )
    novel = make_product(
        db_session,
        books,
        name="Mystery Novel",
        slug="mystery-novel",
        price=Decimal("399.00"),
        created_at=BASE_TIME + timedelta(seconds=2),
        updated_at=BASE_TIME + timedelta(seconds=2),
    )
    make_product(
        db_session,
        electronics,
        name="Hidden Gadget",
        slug="hidden-gadget",
        is_active=False,
        price=Decimal("100.00"),
        created_at=BASE_TIME + timedelta(seconds=3),
        updated_at=BASE_TIME + timedelta(seconds=3),
    )
    make_product(
        db_session,
        inactive_cat,
        name="Orphaned Item",
        slug="orphaned-item",
        price=Decimal("10.00"),
        created_at=BASE_TIME + timedelta(seconds=4),
        updated_at=BASE_TIME + timedelta(seconds=4),
    )

    return {
        "electronics": electronics,
        "books": books,
        "phone": phone,
        "laptop": laptop,
        "novel": novel,
    }


def test_list_products_returns_active_only_newest_first(
    client: TestClient, db_session: Session
) -> None:
    _seed_catalog(db_session)

    response = client.get("/api/v1/products")

    assert response.status_code == 200
    body = response.json()
    assert body["page"] == 1
    assert body["page_size"] == 12
    assert body["total"] == 3
    slugs = [item["slug"] for item in body["items"]]
    assert slugs == ["mystery-novel", "laptop-pro", "pixel-phone"]
    assert "hidden-gadget" not in slugs
    assert "orphaned-item" not in slugs


def test_list_products_includes_category_summary_and_decimal_price(
    client: TestClient, db_session: Session
) -> None:
    electronics = make_category(db_session, name="Electronics", slug="electronics")
    make_product(
        db_session,
        electronics,
        name="Precise Price",
        slug="precise-price",
        price=Decimal("499.99"),
    )

    response = client.get("/api/v1/products")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["category"] == {
        "id": electronics.id,
        "name": "Electronics",
        "slug": "electronics",
    }
    # Decimal must stay precise in JSON (string), never a float.
    assert item["price"] == "499.99"
    assert isinstance(item["price"], str)
    assert item["stock_quantity"] == 10
    assert "description" in item
    assert "image_url" in item
    assert "created_at" in item


def test_list_products_filters_by_category_slug(
    client: TestClient, db_session: Session
) -> None:
    _seed_catalog(db_session)

    response = client.get("/api/v1/products", params={"category": "books"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["slug"] == "mystery-novel"
    assert body["items"][0]["category"]["slug"] == "books"


def test_list_products_unknown_category_slug_returns_empty_page(
    client: TestClient, db_session: Session
) -> None:
    _seed_catalog(db_session)

    response = client.get("/api/v1/products", params={"category": "does-not-exist"})

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "page": 1,
        "page_size": 12,
        "total": 0,
    }


def test_list_products_inactive_category_slug_returns_empty_page(
    client: TestClient, db_session: Session
) -> None:
    _seed_catalog(db_session)

    response = client.get("/api/v1/products", params={"category": "retired"})

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["items"] == []


def test_list_products_search_q_is_case_insensitive(
    client: TestClient, db_session: Session
) -> None:
    _seed_catalog(db_session)

    response = client.get("/api/v1/products", params={"q": "pixel"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "Pixel Phone"


def test_list_products_search_q_escapes_like_wildcards(
    client: TestClient, db_session: Session
) -> None:
    category = make_category(db_session)
    make_product(db_session, category, name="100% Cotton Tee", slug=unique("tee"))
    make_product(db_session, category, name="Plain Tee", slug=unique("plain"))

    response = client.get("/api/v1/products", params={"q": "100%"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "100% Cotton Tee"


def test_list_products_blank_q_is_ignored(
    client: TestClient, db_session: Session
) -> None:
    _seed_catalog(db_session)

    response = client.get("/api/v1/products", params={"q": "   "})

    assert response.status_code == 200
    assert response.json()["total"] == 3


def test_list_products_pagination(client: TestClient, db_session: Session) -> None:
    category = make_category(db_session, slug="paged")
    for index in range(5):
        make_product(
            db_session,
            category,
            name=f"Item {index}",
            slug=f"item-{index}-{unique('x')}",
            created_at=BASE_TIME + timedelta(seconds=index),
            updated_at=BASE_TIME + timedelta(seconds=index),
        )

    page1 = client.get("/api/v1/products", params={"page": 1, "page_size": 2})
    page2 = client.get("/api/v1/products", params={"page": 2, "page_size": 2})
    page3 = client.get("/api/v1/products", params={"page": 3, "page_size": 2})

    assert page1.status_code == 200
    assert page1.json()["total"] == 5
    assert page1.json()["page"] == 1
    assert page1.json()["page_size"] == 2
    assert len(page1.json()["items"]) == 2

    assert page2.status_code == 200
    assert len(page2.json()["items"]) == 2
    assert page2.json()["page"] == 2

    assert page3.status_code == 200
    assert len(page3.json()["items"]) == 1

    all_slugs = (
        [i["slug"] for i in page1.json()["items"]]
        + [i["slug"] for i in page2.json()["items"]]
        + [i["slug"] for i in page3.json()["items"]]
    )
    assert len(all_slugs) == len(set(all_slugs))
    # Newest first across pages.
    assert page1.json()["items"][0]["name"] == "Item 4"


def test_list_products_rejects_invalid_pagination(client: TestClient) -> None:
    assert client.get("/api/v1/products", params={"page": 0}).status_code == 422
    assert client.get("/api/v1/products", params={"page_size": 0}).status_code == 422
    assert client.get("/api/v1/products", params={"page_size": 51}).status_code == 422


def test_list_products_combines_category_and_search(
    client: TestClient, db_session: Session
) -> None:
    _seed_catalog(db_session)

    response = client.get(
        "/api/v1/products",
        params={"category": "electronics", "q": "laptop"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["slug"] == "laptop-pro"


def test_get_product_by_slug(client: TestClient, db_session: Session) -> None:
    electronics = make_category(db_session, name="Electronics", slug="electronics")
    make_product(
        db_session,
        electronics,
        name="Pixel Phone",
        slug="pixel-phone",
        price=Decimal("49999.50"),
        description="A phone",
        image_url="https://example.com/phone.jpg",
    )

    response = client.get("/api/v1/products/pixel-phone")

    assert response.status_code == 200
    body = response.json()
    assert body["slug"] == "pixel-phone"
    assert body["name"] == "Pixel Phone"
    assert body["price"] == "49999.50"
    assert body["description"] == "A phone"
    assert body["image_url"] == "https://example.com/phone.jpg"
    assert body["category"]["slug"] == "electronics"


def test_get_product_missing_slug_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/products/does-not-exist")

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"


def test_get_product_inactive_slug_returns_404(
    client: TestClient, db_session: Session
) -> None:
    category = make_category(db_session)
    make_product(
        db_session,
        category,
        name="Hidden",
        slug="hidden-product",
        is_active=False,
    )

    response = client.get("/api/v1/products/hidden-product")

    assert response.status_code == 404


def test_get_product_with_inactive_category_returns_404(
    client: TestClient, db_session: Session
) -> None:
    category = make_category(db_session, slug="dead-cat", is_active=False)
    make_product(
        db_session,
        category,
        name="Still Linked",
        slug="still-linked",
        is_active=True,
    )

    response = client.get("/api/v1/products/still-linked")

    assert response.status_code == 404


def test_health_endpoint_unchanged(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
