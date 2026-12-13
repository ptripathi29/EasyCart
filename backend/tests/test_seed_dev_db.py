"""Safety and idempotency tests for the development catalogue seeder.

These tests never open ``easycart_db`` or ``easycart_test_db``. Safety gates are
pure; catalogue seeding is exercised with an in-memory fake session.
"""

from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
SCRIPT_PATH = BACKEND_DIR / "scripts" / "seed_dev_db.py"


def _load_seed_module():
    """Load ``scripts/seed_dev_db.py`` as a module without executing ``main``."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    spec = importlib.util.spec_from_file_location("seed_dev_db", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Avoid re-executing module-level side effects if already loaded.
    if "seed_dev_db" in sys.modules:
        return sys.modules["seed_dev_db"]
    sys.modules["seed_dev_db"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def seed_mod():
    return _load_seed_module()


class _FakeSession:
    """Minimal session stand-in for idempotent seed_catalogue tests."""

    def __init__(self) -> None:
        self.categories: dict[str, SimpleNamespace] = {}
        self.products: dict[str, SimpleNamespace] = {}
        self._next_category_id = 1
        self._next_product_id = 1
        self.added: list[object] = []

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def flush(self) -> None:
        for obj in list(self.added):
            slug = getattr(obj, "slug", None)
            if obj.__class__.__name__ == "Category" and slug not in self.categories:
                obj.id = self._next_category_id
                self._next_category_id += 1
                self.categories[slug] = obj
            elif obj.__class__.__name__ == "Product" and slug not in self.products:
                obj.id = self._next_product_id
                self._next_product_id += 1
                self.products[slug] = obj
        self.added.clear()


def test_ensure_dev_database_name_accepts_only_easycart_db(seed_mod) -> None:
    assert seed_mod.ensure_dev_database_name("easycart_db") == "easycart_db"


def test_ensure_dev_database_name_rejects_test_db(seed_mod) -> None:
    with pytest.raises(SystemExit) as exc_info:
        seed_mod.ensure_dev_database_name("easycart_test_db")
    assert "easycart_test_db" in str(exc_info.value)
    assert "never writes" in str(exc_info.value).lower() or "Refusing" in str(exc_info.value)


def test_ensure_dev_database_name_rejects_unknown_databases(seed_mod) -> None:
    for name in ("", "mysql", "easycart", "easycart_db_backup", "production"):
        with pytest.raises(SystemExit) as exc_info:
            seed_mod.ensure_dev_database_name(name)
        assert "easycart_db" in str(exc_info.value)


def test_seed_catalogue_defines_expected_shape(seed_mod) -> None:
    assert len(seed_mod.DEV_CATEGORIES) == 5
    assert {c.slug for c in seed_mod.DEV_CATEGORIES} == {
        "electronics",
        "fashion",
        "home-kitchen",
        "beauty",
        "accessories",
    }
    assert len(seed_mod.DEV_PRODUCTS) == 20
    assert {c.name for c in seed_mod.DEV_CATEGORIES} == {
        "Electronics",
        "Fashion",
        "Home & Kitchen",
        "Beauty",
        "Accessories",
    }
    slugs = [p.slug for p in seed_mod.DEV_PRODUCTS]
    assert len(slugs) == len(set(slugs))
    for product in seed_mod.DEV_PRODUCTS:
        assert product.price >= Decimal("0.00")
        assert product.stock_quantity >= 0
        assert product.image_url.startswith("https://images.unsplash.com/")
        assert len(product.image_url) <= 500
        assert product.category_slug in {c.slug for c in seed_mod.DEV_CATEGORIES}


def test_seed_catalogue_is_idempotent_with_fake_session(seed_mod, monkeypatch) -> None:
    fake = _FakeSession()

    def find_category(_session, slug: str):
        return fake.categories.get(slug)

    def find_product(_session, slug: str):
        return fake.products.get(slug)

    monkeypatch.setattr(seed_mod, "find_category_by_slug", find_category)
    monkeypatch.setattr(seed_mod, "find_product_by_slug", find_product)

    first = seed_mod.seed_catalogue(fake)
    assert first.categories_created == 5
    assert first.products_created == 20
    assert first.categories_skipped == 0
    assert first.products_skipped == 0
    assert len(fake.categories) == 5
    assert len(fake.products) == 20

    second = seed_mod.seed_catalogue(fake)
    assert second.categories_created == 0
    assert second.products_created == 0
    assert second.categories_skipped == 5
    assert second.products_skipped == 20
    assert second.products_updated == 0
    assert len(fake.categories) == 5
    assert len(fake.products) == 20


def test_require_dev_database_url_accepts_easycart_db_without_connecting(
    seed_mod, monkeypatch
) -> None:
    class FakeSettings:
        database_url = SimpleNamespace(
            get_secret_value=lambda: (
                "mysql+pymysql://u:p@127.0.0.1:3306/easycart_db?charset=utf8mb4"
            )
        )
        test_database_url = SimpleNamespace(
            get_secret_value=lambda: (
                "mysql+pymysql://u:p@127.0.0.1:3306/easycart_test_db?charset=utf8mb4"
            )
        )

    monkeypatch.setattr(seed_mod, "get_settings", lambda: FakeSettings())
    url = seed_mod.require_dev_database_url()
    assert "easycart_db" in url


def test_require_dev_database_url_rejects_test_database_name(
    seed_mod, monkeypatch
) -> None:
    class FakeSettings:
        database_url = SimpleNamespace(
            get_secret_value=lambda: (
                "mysql+pymysql://u:p@127.0.0.1:3306/easycart_test_db?charset=utf8mb4"
            )
        )
        test_database_url = None

    monkeypatch.setattr(seed_mod, "get_settings", lambda: FakeSettings())
    with pytest.raises(SystemExit) as exc_info:
        seed_mod.require_dev_database_url()
    assert "easycart_test_db" in str(exc_info.value)


def test_seed_catalogue_creates_only_missing_products(seed_mod, monkeypatch) -> None:
    fake = _FakeSession()
    # Pretend categories already exist; only products should be inserted.
    for index, spec in enumerate(seed_mod.DEV_CATEGORIES, start=1):
        fake.categories[spec.slug] = SimpleNamespace(id=index, slug=spec.slug, name=spec.name)

    monkeypatch.setattr(
        seed_mod,
        "find_category_by_slug",
        lambda _s, slug: fake.categories.get(slug),
    )
    monkeypatch.setattr(
        seed_mod,
        "find_product_by_slug",
        lambda _s, slug: fake.products.get(slug),
    )

    stats = seed_mod.seed_catalogue(fake)
    assert stats.categories_created == 0
    assert stats.categories_skipped == 5
    assert stats.products_created == 20
    assert len(fake.products) == 20
