from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import MYSQL_TABLE_OPTIONS, IdMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.product import Product


class Category(IdMixin, TimestampMixin, Base):
    """Flat product category (no parent/child hierarchy)."""

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("name"),  # uq_categories_name
        UniqueConstraint("slug"),  # uq_categories_slug
        MYSQL_TABLE_OPTIONS,
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))

    products: Mapped[list["Product"]] = relationship(back_populates="category")
