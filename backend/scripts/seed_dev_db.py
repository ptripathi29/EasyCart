"""
Idempotent development catalogue seeder for EasyCart.

Safety:
- Connects ONLY via DATABASE_URL.
- Refuses to run unless the resolved database name is exactly ``easycart_db``.
- Refuses ``easycart_test_db`` and every other database name.
- Never drops, truncates, or deletes existing rows — only inserts missing slugs.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from sqlalchemy import make_url, select, text
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.session import build_engine  # noqa: E402
from app.models import Category, Product  # noqa: E402

ALLOWED_DEV_DB = "easycart_db"
FORBIDDEN_TEST_DB = "easycart_test_db"


@dataclass(frozen=True, slots=True)
class CategorySeed:
    name: str
    slug: str
    description: str


@dataclass(frozen=True, slots=True)
class ProductSeed:
    category_slug: str
    name: str
    slug: str
    description: str
    price: Decimal
    stock_quantity: int
    image_url: str


@dataclass(slots=True)
class SeedStats:
    categories_created: int = 0
    categories_skipped: int = 0
    products_created: int = 0
    products_skipped: int = 0
    products_updated: int = 0


# Public Unsplash photos matched to each product (URLs stay under the 500-char limit).
def _img(photo: str) -> str:
    return f"https://images.unsplash.com/{photo}?auto=format&fit=crop&w=800&q=80"


DEV_CATEGORIES: tuple[CategorySeed, ...] = (
    CategorySeed(
        name="Electronics",
        slug="electronics",
        description="Phones, audio, and everyday gadgets.",
    ),
    CategorySeed(
        name="Fashion",
        slug="fashion",
        description="Apparel and footwear for daily wear.",
    ),
    CategorySeed(
        name="Home & Kitchen",
        slug="home-kitchen",
        description="Cookware, storage, and home essentials.",
    ),
    CategorySeed(
        name="Beauty",
        slug="beauty",
        description="Skincare, haircare, and personal care.",
    ),
    CategorySeed(
        name="Accessories",
        slug="accessories",
        description="Bags, watches, and finishing touches.",
    ),
)

DEV_PRODUCTS: tuple[ProductSeed, ...] = (
    # Electronics (4)
    ProductSeed(
        category_slug="electronics",
        name="Wireless Bluetooth Earbuds",
        slug="wireless-bluetooth-earbuds",
        description="Compact true-wireless earbuds with a charging case and clear call mic.",
        price=Decimal("1499.00"),
        stock_quantity=40,
        image_url=_img("photo-1590658268037-6bf12165a8df"),
    ),
    ProductSeed(
        category_slug="electronics",
        name="USB-C Fast Charger 65W",
        slug="usb-c-fast-charger-65w",
        description="GaN wall charger with dual USB-C ports for laptop and phone charging.",
        price=Decimal("2499.00"),
        stock_quantity=35,
        image_url=_img("photo-1583863788434-e58a36330cf0"),
    ),
    ProductSeed(
        category_slug="electronics",
        name="Portable Power Bank 20000mAh",
        slug="portable-power-bank-20000mah",
        description="High-capacity power bank with USB-C PD input/output for travel days.",
        price=Decimal("1899.00"),
        stock_quantity=28,
        image_url=_img("photo-1592899677977-9c10ca588bbd"),
    ),
    ProductSeed(
        category_slug="electronics",
        name="Noise Cancelling Headphones",
        slug="noise-cancelling-headphones",
        description="Over-ear headphones with active noise cancelling and 30-hour battery life.",
        price=Decimal("4999.00"),
        stock_quantity=18,
        image_url=_img("photo-1505740420928-5e560c06d30e"),
    ),
    # Fashion (4)
    ProductSeed(
        category_slug="fashion",
        name="Cotton Crew Neck T-Shirt",
        slug="cotton-crew-neck-tshirt",
        description="Soft mid-weight cotton tee with a regular fit for everyday wear.",
        price=Decimal("599.00"),
        stock_quantity=80,
        image_url=_img("photo-1521572163474-6864f9cf17ab"),
    ),
    ProductSeed(
        category_slug="fashion",
        name="Slim Fit Denim Jeans",
        slug="slim-fit-denim-jeans",
        description="Stretch denim jeans with a slim silhouette and classic five-pocket design.",
        price=Decimal("1799.00"),
        stock_quantity=45,
        image_url=_img("photo-1542272604-787c3835535d"),
    ),
    ProductSeed(
        category_slug="fashion",
        name="Lightweight Running Shoes",
        slug="lightweight-running-shoes",
        description="Breathable mesh runners with cushioned soles for city and track use.",
        price=Decimal("2999.00"),
        stock_quantity=32,
        image_url=_img("photo-1542291026-7eec264c27ff"),
    ),
    ProductSeed(
        category_slug="fashion",
        name="Quilted Winter Jacket",
        slug="quilted-winter-jacket",
        description="Water-resistant quilted jacket with a warm lining and zippered pockets.",
        price=Decimal("3499.00"),
        stock_quantity=22,
        image_url=_img("photo-1551028719-00167b16eac5"),
    ),
    # Home & Kitchen (4)
    ProductSeed(
        category_slug="home-kitchen",
        name="Stainless Steel Cookware Set",
        slug="stainless-steel-cookware-set",
        description="Three-piece stainless set with lids for everyday stovetop cooking.",
        price=Decimal("4599.00"),
        stock_quantity=15,
        image_url=_img("photo-1556910103-1c02745aae4d"),
    ),
    ProductSeed(
        category_slug="home-kitchen",
        name="Ceramic Non-Stick Frying Pan",
        slug="ceramic-nonstick-frying-pan",
        description="28 cm ceramic-coated pan for eggs, sautés, and quick weeknight meals.",
        price=Decimal("1299.00"),
        stock_quantity=36,
        image_url=_img("photo-1556911220-bff31c812dce"),
    ),
    ProductSeed(
        category_slug="home-kitchen",
        name="Electric Kettle 1.7L",
        slug="electric-kettle-1-7l",
        description="Auto-shutoff kettle with boil-dry protection and a cordless base.",
        price=Decimal("1599.00"),
        stock_quantity=40,
        image_url=_img("photo-1571934811356-5cc061b6821f"),
    ),
    ProductSeed(
        category_slug="home-kitchen",
        name="Bamboo Cutting Board",
        slug="bamboo-cutting-board",
        description="Thick bamboo board with juice groove, suitable for veg and bread prep.",
        price=Decimal("799.00"),
        stock_quantity=55,
        image_url=_img("photo-1606313564200-e75d5e30476c"),
    ),
    # Beauty (4)
    ProductSeed(
        category_slug="beauty",
        name="Vitamin C Face Serum",
        slug="vitamin-c-face-serum",
        description="Brightening serum with vitamin C for daily morning skincare routines.",
        price=Decimal("899.00"),
        stock_quantity=60,
        image_url=_img("photo-1611930022073-b7a4ba5fcccd"),
    ),
    ProductSeed(
        category_slug="beauty",
        name="Hydrating Moisturiser 50ml",
        slug="hydrating-moisturiser-50ml",
        description="Lightweight moisturiser that locks in moisture without a greasy finish.",
        price=Decimal("749.00"),
        stock_quantity=70,
        image_url=_img("photo-1556228578-0d85b1a4d571"),
    ),
    ProductSeed(
        category_slug="beauty",
        name="Gentle Foaming Face Wash",
        slug="gentle-foaming-face-wash",
        description="Sulphate-free foaming cleanser for normal to combination skin.",
        price=Decimal("449.00"),
        stock_quantity=90,
        image_url=_img("photo-1556228720-195a672e8a03"),
    ),
    ProductSeed(
        category_slug="beauty",
        name="Hair Care Shampoo 250ml",
        slug="hair-care-shampoo-250ml",
        description="Everyday shampoo that cleanses while helping reduce dryness.",
        price=Decimal("399.00"),
        stock_quantity=85,
        image_url=_img("photo-1535585209827-a15fcdbc4c2d"),
    ),
    # Accessories (4)
    ProductSeed(
        category_slug="accessories",
        name="Leather Crossbody Bag",
        slug="leather-crossbody-bag",
        description="Compact crossbody bag with an adjustable strap and secure zip pocket.",
        price=Decimal("2199.00"),
        stock_quantity=25,
        image_url=_img("photo-1584917865442-de89df76afd3"),
    ),
    ProductSeed(
        category_slug="accessories",
        name="Minimal Analog Watch",
        slug="minimal-analog-watch",
        description="Slim analog watch with a stainless case and interchangeable strap.",
        price=Decimal("2799.00"),
        stock_quantity=20,
        image_url=_img("photo-1524592094714-0f0654e20314"),
    ),
    ProductSeed(
        category_slug="accessories",
        name="Polarised Sunglasses",
        slug="polarised-sunglasses",
        description="UV-protective polarised lenses in a lightweight acetate frame.",
        price=Decimal("1299.00"),
        stock_quantity=48,
        image_url=_img("photo-1572635196237-14b3f281503f"),
    ),
    ProductSeed(
        category_slug="accessories",
        name="Canvas Weekender Tote",
        slug="canvas-weekender-tote",
        description="Roomy canvas tote with interior pockets for short trips and markets.",
        price=Decimal("1699.00"),
        stock_quantity=30,
        image_url=_img("photo-1547949003-9792a18a2601"),
    ),
)


def ensure_dev_database_name(database_name: str | None) -> str:
    """Raise ``SystemExit`` unless ``database_name`` is exactly ``easycart_db``."""
    name = (database_name or "").strip()
    if name == FORBIDDEN_TEST_DB:
        raise SystemExit(
            f"Refusing development seed: database is {name!r}. "
            f"This seeder never writes to {FORBIDDEN_TEST_DB}."
        )
    if name != ALLOWED_DEV_DB:
        raise SystemExit(
            f"Refusing development seed: database is {name!r}, "
            f"expected {ALLOWED_DEV_DB!r}."
        )
    return name


def require_dev_database_url() -> str:
    """Return DATABASE_URL only when its database name is ``easycart_db``."""
    settings = get_settings()
    url = settings.database_url.get_secret_value()
    parsed_name = make_url(url).database or ""
    ensure_dev_database_name(parsed_name)

    if settings.test_database_url is not None:
        test_name = make_url(settings.test_database_url.get_secret_value()).database or ""
        if parsed_name == test_name:
            raise SystemExit(
                "Refusing development seed: DATABASE_URL must not point at the test database."
            )
    return url


def find_category_by_slug(session: Session, slug: str) -> Category | None:
    return session.scalar(select(Category).where(Category.slug == slug))


def find_product_by_slug(session: Session, slug: str) -> Product | None:
    return session.scalar(select(Product).where(Product.slug == slug))


def seed_catalogue(session: Session) -> SeedStats:
    """Insert missing categories/products by slug.

    Never deletes rows. Existing products may refresh ``image_url`` only when it differs
    from the seed catalogue (still no truncate/drop).
    """
    stats = SeedStats()
    category_ids: dict[str, int] = {}

    for spec in DEV_CATEGORIES:
        existing = find_category_by_slug(session, spec.slug)
        if existing is not None:
            category_ids[spec.slug] = existing.id
            stats.categories_skipped += 1
            continue
        category = Category(
            name=spec.name,
            slug=spec.slug,
            description=spec.description,
            is_active=True,
        )
        session.add(category)
        session.flush()
        category_ids[spec.slug] = category.id
        stats.categories_created += 1

    for spec in DEV_PRODUCTS:
        if len(spec.image_url) > 500:
            raise RuntimeError(f"image_url exceeds 500 characters for {spec.slug!r}")
        existing = find_product_by_slug(session, spec.slug)
        if existing is not None:
            if existing.image_url != spec.image_url:
                existing.image_url = spec.image_url
                stats.products_updated += 1
            else:
                stats.products_skipped += 1
            continue
        category_id = category_ids.get(spec.category_slug)
        if category_id is None:
            raise RuntimeError(
                f"Missing category {spec.category_slug!r} for product {spec.slug!r}"
            )
        product = Product(
            category_id=category_id,
            name=spec.name,
            slug=spec.slug,
            description=spec.description,
            price=spec.price,
            stock_quantity=spec.stock_quantity,
            image_url=spec.image_url,
            is_active=True,
        )
        session.add(product)
        session.flush()
        stats.products_created += 1

    return stats


def run_seed() -> SeedStats:
    """Connect to ``easycart_db``, re-check the live database name, then seed in one transaction."""
    settings = get_settings()
    url = require_dev_database_url()
    engine = build_engine(url, settings)
    try:
        with Session(engine) as session:
            with session.begin():
                live_name = session.execute(text("SELECT DATABASE()")).scalar()
                ensure_dev_database_name(live_name)
                return seed_catalogue(session)
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Idempotent seed of sample catalogue data into easycart_db only."
    )
    parser.parse_args()
    stats = run_seed()
    print(
        f"Seeded {ALLOWED_DEV_DB}: "
        f"categories +{stats.categories_created} (skipped {stats.categories_skipped}), "
        f"products +{stats.products_created} "
        f"(updated images {stats.products_updated}, skipped {stats.products_skipped})."
    )


if __name__ == "__main__":
    main()
