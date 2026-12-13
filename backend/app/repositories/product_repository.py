from collections.abc import Sequence

from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import Session, contains_eager

from app.models import Category, Product


def escape_like(value: str) -> str:
    """Escape ``\\``, ``%`` and ``_`` so user search text is matched literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class ProductRepository:
    """Database access for catalog products."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def _filtered_query(
        self,
        *,
        category_slug: str | None,
        name_query: str | None,
    ) -> Select[tuple[Product]]:
        stmt: Select[tuple[Product]] = (
            select(Product)
            .join(Category, Product.category_id == Category.id)
            .where(Product.is_active.is_(True), Category.is_active.is_(True))
        )
        if category_slug is not None:
            stmt = stmt.where(Category.slug == category_slug)
        if name_query is not None:
            pattern = f"%{escape_like(name_query)}%"
            # unicode_ci makes LIKE case-insensitive; escape keeps %/_ literal.
            stmt = stmt.where(Product.name.like(pattern, escape="\\"))
        return stmt

    def count_active(
        self,
        *,
        category_slug: str | None = None,
        name_query: str | None = None,
    ) -> int:
        base = self._filtered_query(category_slug=category_slug, name_query=name_query)
        stmt = select(func.count()).select_from(base.subquery())
        return int(self._session.scalar(stmt) or 0)

    def list_active(
        self,
        *,
        category_slug: str | None = None,
        name_query: str | None = None,
        offset: int = 0,
        limit: int = 12,
    ) -> list[Product]:
        """Active products with category loaded via the same JOIN (no N+1)."""
        stmt = (
            self._filtered_query(category_slug=category_slug, name_query=name_query)
            .options(contains_eager(Product.category))
            .order_by(Product.created_at.desc(), Product.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._session.scalars(stmt).unique().all())

    def get_active_by_slug(self, slug: str) -> Product | None:
        stmt = (
            select(Product)
            .join(Category, Product.category_id == Category.id)
            .options(contains_eager(Product.category))
            .where(
                Product.slug == slug,
                Product.is_active.is_(True),
                Category.is_active.is_(True),
            )
        )
        return self._session.scalars(stmt).unique().first()

    def get_active_by_id(self, product_id: int, *, for_update: bool = False) -> Product | None:
        """Active product (+ active category), optionally row-locked for stock checks."""
        stmt = (
            select(Product)
            .join(Category, Product.category_id == Category.id)
            .options(contains_eager(Product.category))
            .where(
                Product.id == product_id,
                Product.is_active.is_(True),
                Category.is_active.is_(True),
            )
        )
        if for_update:
            stmt = stmt.with_for_update(of=Product)
        return self._session.scalars(stmt).unique().first()

    def lock_by_ids_ordered(self, product_ids: Sequence[int]) -> dict[int, Product]:
        """Lock product rows in ascending id order (deadlock-safe). Category is joined.

        Returns every matching product (active or not) so the caller can distinguish
        missing vs inactive. Keys are product ids.
        """
        if not product_ids:
            return {}
        ordered_ids = sorted(set(product_ids))
        stmt = (
            select(Product)
            .join(Category, Product.category_id == Category.id)
            .options(contains_eager(Product.category))
            .where(Product.id.in_(ordered_ids))
            .order_by(Product.id.asc())
            .with_for_update(of=Product)
        )
        products = list(self._session.scalars(stmt).unique().all())
        return {product.id: product for product in products}

    def decrement_stock(self, product_id: int, quantity: int) -> bool:
        """Atomically reduce stock if enough remains. Returns True when one row was updated."""
        result = self._session.execute(
            update(Product)
            .where(
                Product.id == product_id,
                Product.stock_quantity >= quantity,
            )
            .values(stock_quantity=Product.stock_quantity - quantity)
        )
        return int(result.rowcount or 0) == 1
