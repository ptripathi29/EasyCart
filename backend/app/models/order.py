import enum
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import (
    MYSQL_TABLE_OPTIONS,
    UNSIGNED_BIGINT,
    CreatedAtMixin,
    IdMixin,
    TimestampMixin,
)

if TYPE_CHECKING:
    from app.models.product import Product


class OrderStatus(enum.StrEnum):
    """Order lifecycle. Allowed transitions are enforced in the service layer:

    pending -> confirmed | cancelled;  confirmed -> shipped | cancelled;
    shipped and cancelled are final.
    """

    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"


class Order(IdMixin, TimestampMixin, Base):
    """A placed order. Independent of the cart it came from and of later catalog changes."""

    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("reference"),  # uq_orders_reference
        CheckConstraint("total_amount >= 0", name="total_amount_non_negative"),
        Index("ix_orders_status_created_at", "status", "created_at"),
        Index("ix_orders_customer_email", "customer_email"),
        Index("ix_orders_created_at", "created_at"),
        MYSQL_TABLE_OPTIONS,
    )

    # Public, random, non-sequential order number (e.g. "EC-7K3Q9XZP"); case-sensitive ASCII.
    reference: Mapped[str] = mapped_column(
        VARCHAR(20, charset="ascii", collation="ascii_bin"), nullable=False
    )
    # Stored as VARCHAR(20) + CHECK constraint (ck_orders_status_valid), not a native MySQL ENUM.
    status: Mapped[OrderStatus] = mapped_column(
        Enum(
            OrderStatus,
            name="status_valid",
            native_enum=False,
            length=20,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        server_default=OrderStatus.PENDING.value,
    )

    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(254), nullable=False)
    customer_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)

    shipping_address_line1: Mapped[str] = mapped_column(String(200), nullable=False)
    shipping_address_line2: Mapped[str | None] = mapped_column(String(200), nullable=True)
    shipping_city: Mapped[str] = mapped_column(String(100), nullable=False)
    shipping_state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    shipping_postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    shipping_country: Mapped[str] = mapped_column(String(100), nullable=False)

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Sum of item unit_price x quantity in INR (no tax or shipping)",
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OrderItem.id",
        lazy="selectin",
    )


class OrderItem(IdMixin, CreatedAtMixin, Base):
    """Historical snapshot of one purchased line: name and price as they were at purchase."""

    __tablename__ = "order_items"
    __table_args__ = (
        UniqueConstraint("order_id", "product_id", name="uq_order_items_order_id_product_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
        Index("ix_order_items_product_id", "product_id"),
        MYSQL_TABLE_OPTIONS,
    )

    order_id: Mapped[int] = mapped_column(
        UNSIGNED_BIGINT, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    # RESTRICT: a product that has been ordered can never be hard-deleted (deactivate it instead).
    product_id: Mapped[int] = mapped_column(
        UNSIGNED_BIGINT, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    product_name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, comment="Price per unit at purchase time, in INR"
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()
