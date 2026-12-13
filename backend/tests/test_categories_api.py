from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import make_category, make_product


def test_list_categories_returns_active_only_ordered_by_name(
    client: TestClient, db_session: Session
) -> None:
    make_category(db_session, name="Zebras", slug="zebras")
    make_category(db_session, name="Apples", slug="apples")
    make_category(db_session, name="Hidden", slug="hidden", is_active=False)

    response = client.get("/api/v1/categories")

    assert response.status_code == 200
    body = response.json()
    names = [item["name"] for item in body["items"]]
    assert names == ["Apples", "Zebras"]
    assert all(item["slug"] for item in body["items"])
    assert "description" in body["items"][0]
    assert "created_at" in body["items"][0]


def test_list_categories_empty_when_none_active(
    client: TestClient, db_session: Session
) -> None:
    make_category(db_session, name="Gone", slug="gone", is_active=False)

    response = client.get("/api/v1/categories")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_list_categories_does_not_require_products(
    client: TestClient, db_session: Session
) -> None:
    make_category(db_session, name="Empty Shelf", slug="empty-shelf")
    make_product(db_session)  # unrelated product in another category

    response = client.get("/api/v1/categories")

    assert response.status_code == 200
    slugs = {item["slug"] for item in response.json()["items"]}
    assert "empty-shelf" in slugs
