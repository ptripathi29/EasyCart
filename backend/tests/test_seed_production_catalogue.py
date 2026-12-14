"""Safety and idempotency tests for the production catalogue seeder.

These tests never open a database connection. Catalogue writes are exercised
with an in-memory fake session, and the transaction boundary is a fake session.
"""

from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
SCRIPT_PATH = BACKEND_DIR / "scripts" / "seed_production_catalogue.py"

SECRET_PASSWORD = "s3cr3t-not-for-logs"
PRODUCTION_URL = (
    f"mysql+pymysql://app_user:{SECRET_PASSWORD}@db.internal:3306/railway?charset=utf8mb4"
)
TEST_URL = (
    f"mysql+pymysql://app_user:{SECRET_PASSWORD}@127.0.0.1:3306/easycart_test_db?charset=utf8mb4"
)


def _load_module():
    """Load the seeder without executing ``main``."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    spec = importlib.util.spec_from_file_location("seed_production_catalogue", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    if "seed_production_catalogue" in sys.modules:
        return sys.modules["seed_production_catalogue"]
    sys.modules["seed_production_catalogue"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def prod_mod():
    return _load_module()


def _settings(
    *,
    app_env: str = "production",
    database_url: str = PRODUCTION_URL,
    test_database_url: str | None = TEST_URL,
) -> SimpleNamespace:
    return SimpleNamespace(
        app_env=app_env,
        database_url=SimpleNamespace(get_secret_value=lambda: database_url),
        test_database_url=(
            None
            if test_database_url is None
            else SimpleNamespace(get_secret_value=lambda: test_database_url)
        ),
    )


def _assert_no_credentials(message: str) -> None:
    assert SECRET_PASSWORD not in message
    assert "mysql+pymysql://" not in message
    assert "db.internal" not in message
    assert "app_user" not in message


class _FakeSession:
    """Minimal session stand-in. Existing rows are plain namespaces the seeder must not edit."""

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


def _bind_finders(prod_mod, fake: _FakeSession, monkeypatch) -> None:
    monkeypatch.setattr(
        prod_mod.seed_dev_db,
        "find_category_by_slug",
        lambda _session, slug: fake.categories.get(slug),
    )
    monkeypatch.setattr(
        prod_mod.seed_dev_db,
        "find_product_by_slug",
        lambda _session, slug: fake.products.get(slug),
    )


def test_reuses_development_catalogue(prod_mod) -> None:
    assert len(prod_mod.DEV_CATEGORIES) == 5
    assert len(prod_mod.DEV_PRODUCTS) == 20
    assert prod_mod.DEV_CATEGORIES is prod_mod.seed_dev_db.DEV_CATEGORIES
    assert prod_mod.DEV_PRODUCTS is prod_mod.seed_dev_db.DEV_PRODUCTS
    assert {item.slug for item in prod_mod.DEV_CATEGORIES} == {
        "electronics",
        "fashion",
        "home-kitchen",
        "beauty",
        "accessories",
    }


def test_ensure_production_target_accepts_production_database(prod_mod) -> None:
    assert prod_mod.ensure_production_target("production", "railway", "easycart_test_db") == "railway"


def test_ensure_production_target_requires_production_env(prod_mod) -> None:
    for app_env in ("", "development", "test", "staging"):
        with pytest.raises(prod_mod.ProductionSeedRefused) as exc_info:
            prod_mod.ensure_production_target(app_env, "railway", "easycart_test_db")
        message = str(exc_info.value)
        assert "production" in message.lower()
        _assert_no_credentials(message)


def test_ensure_production_target_rejects_local_and_empty_names(prod_mod) -> None:
    for name in ("", "easycart_db", "easycart_test_db"):
        with pytest.raises(prod_mod.ProductionSeedRefused) as exc_info:
            prod_mod.ensure_production_target("production", name, "easycart_test_db")
        _assert_no_credentials(str(exc_info.value))


def test_ensure_production_target_rejects_test_database_alias(prod_mod) -> None:
    with pytest.raises(prod_mod.ProductionSeedRefused) as exc_info:
        prod_mod.ensure_production_target("production", "railway", "railway")
    assert "TEST_DATABASE_URL" in str(exc_info.value)
    _assert_no_credentials(str(exc_info.value))


def test_ensure_live_database_name_must_match_expected(prod_mod) -> None:
    assert prod_mod.ensure_live_database_name("railway", "railway") == "railway"
    with pytest.raises(prod_mod.ProductionSeedRefused) as exc_info:
        prod_mod.ensure_live_database_name("easycart_db", "railway")
    message = str(exc_info.value)
    assert "easycart_db" in message
    assert "railway" in message
    _assert_no_credentials(message)


def test_require_production_database_url_does_not_reveal_credentials(prod_mod, monkeypatch) -> None:
    monkeypatch.setattr(prod_mod, "get_settings", lambda: _settings(app_env="development"))
    with pytest.raises(prod_mod.ProductionSeedRefused) as exc_info:
        prod_mod.require_production_database_url()
    _assert_no_credentials(str(exc_info.value))


def test_require_production_database_url_returns_name_only_in_the_pair(prod_mod, monkeypatch) -> None:
    monkeypatch.setattr(prod_mod, "get_settings", lambda: _settings())
    url, name = prod_mod.require_production_database_url()
    assert name == "railway"
    assert SECRET_PASSWORD in url
    assert name != url


def test_main_requires_confirm_production(prod_mod, monkeypatch) -> None:
    monkeypatch.setattr(
        prod_mod,
        "run_seed",
        lambda: (_ for _ in ()).throw(AssertionError("run_seed must not be called")),
    )
    with pytest.raises(SystemExit) as exc_info:
        prod_mod.main([])
    message = str(exc_info.value)
    assert exc_info.value.code is None or exc_info.value.code == 1 or "--confirm-production" in message
    assert "confirm-production" in message
    _assert_no_credentials(message)


def test_insert_is_idempotent_and_does_not_overwrite_existing_rows(prod_mod, monkeypatch) -> None:
    fake = _FakeSession()
    _bind_finders(prod_mod, fake, monkeypatch)

    kept_category = SimpleNamespace(
        id=50,
        slug="electronics",
        name="Store Electronics",
        description="Already curated",
        is_active=False,
    )
    kept_product = SimpleNamespace(
        id=80,
        slug="wireless-bluetooth-earbuds",
        name="Shop earbuds",
        description="Do not replace",
        price=Decimal("10.00"),
        stock_quantity=2,
        image_url="https://cdn.example.test/existing.jpg",
        is_active=False,
        category_id=50,
    )
    fake.categories[kept_category.slug] = kept_category
    fake.products[kept_product.slug] = kept_product
    fake._next_category_id = 51
    fake._next_product_id = 81

    first = prod_mod.insert_missing_catalogue(fake)
    assert first.categories_created == 4
    assert first.categories_skipped == 1
    assert first.products_created == 19
    assert first.products_skipped == 1
    assert kept_category.name == "Store Electronics"
    assert kept_category.description == "Already curated"
    assert kept_category.is_active is False
    assert kept_product.name == "Shop earbuds"
    assert kept_product.description == "Do not replace"
    assert kept_product.price == Decimal("10.00")
    assert kept_product.stock_quantity == 2
    assert kept_product.image_url == "https://cdn.example.test/existing.jpg"
    assert kept_product.is_active is False
    assert kept_product.category_id == 50

    second = prod_mod.insert_missing_catalogue(fake)
    assert second.categories_created == 0
    assert second.categories_skipped == 5
    assert second.products_created == 0
    assert second.products_skipped == 20
    assert len(fake.categories) == 5
    assert len(fake.products) == 20
    assert kept_product.image_url == "https://cdn.example.test/existing.jpg"
    assert kept_category.name == "Store Electronics"


def test_run_seed_checks_live_name_before_insert_and_rolls_back(prod_mod, monkeypatch) -> None:
    events: list[str] = []

    class _Begin:
        def __enter__(self):
            events.append("begin")
            return self

        def __exit__(self, exc_type, exc, tb):
            events.append("rollback" if exc_type else "commit")
            return False

    class _Session:
        def begin(self):
            return _Begin()

        def execute(self, _statement):
            events.append("select-database")
            return SimpleNamespace(scalar=lambda: "easycart_db")

    class _SessionContext:
        def __init__(self, _engine):
            pass

        def __enter__(self):
            return _Session()

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(prod_mod, "get_settings", lambda: _settings())
    monkeypatch.setattr(
        prod_mod,
        "build_engine",
        lambda _url, _settings: SimpleNamespace(dispose=lambda: events.append("dispose")),
    )
    monkeypatch.setattr(prod_mod, "Session", _SessionContext)
    monkeypatch.setattr(
        prod_mod,
        "insert_missing_catalogue",
        lambda _session: events.append("insert") or prod_mod.SeedStats(),
    )

    with pytest.raises(prod_mod.ProductionSeedRefused) as exc_info:
        prod_mod.run_seed()

    _assert_no_credentials(str(exc_info.value))
    assert events.index("select-database") < events.index("rollback")
    assert "insert" not in events
    assert "commit" not in events
    assert events[-1] == "dispose"


def test_run_seed_rolls_back_when_insert_fails(prod_mod, monkeypatch) -> None:
    events: list[str] = []

    class _Begin:
        def __enter__(self):
            events.append("begin")
            return self

        def __exit__(self, exc_type, exc, tb):
            events.append("rollback" if exc_type else "commit")
            return False

    class _Session:
        def begin(self):
            return _Begin()

        def execute(self, _statement):
            return SimpleNamespace(scalar=lambda: "railway")

    class _SessionContext:
        def __init__(self, _engine):
            pass

        def __enter__(self):
            return _Session()

        def __exit__(self, *args):
            return False

    def _fail(_session):
        events.append("insert")
        raise RuntimeError("insert failed")

    monkeypatch.setattr(prod_mod, "get_settings", lambda: _settings())
    monkeypatch.setattr(
        prod_mod,
        "build_engine",
        lambda _url, _settings: SimpleNamespace(dispose=lambda: events.append("dispose")),
    )
    monkeypatch.setattr(prod_mod, "Session", _SessionContext)
    monkeypatch.setattr(prod_mod, "insert_missing_catalogue", _fail)

    with pytest.raises(RuntimeError, match="insert failed"):
        prod_mod.run_seed()

    assert events.index("insert") < events.index("rollback")
    assert "commit" not in events
    assert events[-1] == "dispose"


def test_main_hides_unexpected_errors(prod_mod, monkeypatch, capsys) -> None:
    def _boom():
        raise RuntimeError(f"connected with {PRODUCTION_URL}")

    monkeypatch.setattr(prod_mod, "run_seed", _boom)
    with pytest.raises(SystemExit) as exc_info:
        prod_mod.main(["--confirm-production"])
    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "rolled back" in captured.err
    _assert_no_credentials(captured.err)
    _assert_no_credentials(captured.out)
