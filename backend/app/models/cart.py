from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, UniqueConstraint
from sqlalchemy.dialects.mysql import CHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import MYSQL_TABLE_OPTIONS, UNSIGNED_BIGINT, IdMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.product import Product


class Cart(IdMixin, TimestampMixin, Base):
    """Guest shopping cart.

    The browser holds a random secret token; only its SHA-256 hash (hex, 64 chars) is stored,
    so a database leak does not expose usable cart tokens. See app.core.security.
    """

    __tablename__ = "carts"
    __table_args__ = (
        UniqueConstraint("token_hash"),  # uq_carts_token_hash
        Index("ix_carts_updated_at", "updated_at"),  # for purging abandoned carts
        MYSQL_TABLE_OPTIONS,
    )

    token_hash: Mapped[str] = mapped_column(
        CHAR(64, charset="ascii", collation="ascii_bin"), nullable=False
    )

    items: Mapped[list["CartItem"]] = relationship(
        back_populates="cart",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="CartItem.id",
        lazy="selectin",
    )


class CartItem(IdMixin, TimestampMixin, Base):
    """A product and quantity in a cart. The price is always read live from the product."""

    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("cart_id", "product_id", name="uq_cart_items_cart_id_product_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        Index("ix_cart_items_product_id", "product_id"),
        MYSQL_TABLE_OPTIONS,
    )

    cart_id: Mapped[int] = mapped_column(
        UNSIGNED_BIGINT, ForeignKey("carts.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        UNSIGNED_BIGINT, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    cart: Mapped["Cart"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()
