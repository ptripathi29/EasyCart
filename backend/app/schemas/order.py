import re
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

# Basic email shape without adding the email-validator dependency.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CheckoutRequest(BaseModel):
    """Customer and shipping details. Prices and totals are never accepted from the client."""

    customer_name: str = Field(min_length=1, max_length=120)
    customer_email: str = Field(min_length=3, max_length=254)
    customer_phone: str | None = Field(default=None, max_length=30)
    shipping_address_line1: str = Field(min_length=1, max_length=200)
    shipping_address_line2: str | None = Field(default=None, max_length=200)
    shipping_city: str = Field(min_length=1, max_length=100)
    shipping_state: str | None = Field(default=None, max_length=100)
    shipping_postal_code: str = Field(min_length=1, max_length=20)
    shipping_country: str = Field(min_length=1, max_length=100)

    @field_validator(
        "customer_name",
        "customer_email",
        "shipping_address_line1",
        "shipping_city",
        "shipping_postal_code",
        "shipping_country",
        mode="before",
    )
    @classmethod
    def _strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator(
        "customer_phone",
        "shipping_address_line2",
        "shipping_state",
        mode="before",
    )
    @classmethod
    def _strip_optional(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("customer_email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        if not _EMAIL_RE.match(value):
            raise ValueError("Invalid email address")
        return value.lower()


class OrderItemRead(BaseModel):
    product_id: int
    product_name: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal


class OrderResponse(BaseModel):
    """Full order payload returned by checkout only (includes customer PII).

    The internal numeric database id is intentionally omitted.
    """

    reference: str
    status: str
    currency: str = "INR"
    customer_name: str
    customer_email: str
    customer_phone: str | None
    shipping_address_line1: str
    shipping_address_line2: str | None
    shipping_city: str
    shipping_state: str | None
    shipping_postal_code: str
    shipping_country: str
    total_amount: Decimal
    total_quantity: int
    created_at: datetime
    items: list[OrderItemRead] = Field(default_factory=list)


class PublicOrderResponse(BaseModel):
    """Reference-only order lookup. Omits customer and shipping PII."""

    reference: str
    status: str
    currency: str = "INR"
    total_amount: Decimal
    total_quantity: int
    created_at: datetime
    items: list[OrderItemRead] = Field(default_factory=list)
