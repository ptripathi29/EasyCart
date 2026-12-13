from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import MYSQL_TABLE_OPTIONS, UNSIGNED_BIGINT, IdMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.category import Category


class Product(IdMixin, TimestampMixin, Base):
    """Sellable product. Rows are deactivated (is_active) rather than deleted."""

    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("slug"),  # uq_products_slug
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint("stock_quantity >= 0", name="stock_quantity_non_negative"),
        Index("ix_products_category_id_is_active", "category_id", "is_active"),
        Index("ix_products_is_active_created_at", "is_active", "created_at"),
        Index("ix_products_name", "name"),
        MYSQL_TABLE_OPTIONS,
    )

    category_id: Mapped[int] = mapped_column(
        UNSIGNED_BIGINT, ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, comment="Selling price in INR"
    )
    stock_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))

    category: Mapped["Category"] = relationship(back_populates="products")
