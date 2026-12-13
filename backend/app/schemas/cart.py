from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class AddCartItemRequest(BaseModel):
    product_id: int = Field(ge=1)
    quantity: int = Field(default=1, ge=1, le=999)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=999)


class CartItemProduct(BaseModel):
    """Product fields shown inside a cart line (live from the catalog)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    image_url: str | None
    stock_quantity: int
    is_available: bool


class CartItemRead(BaseModel):
    product_id: int
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    product: CartItemProduct


class CartResponse(BaseModel):
    id: int
    items: list[CartItemRead] = Field(default_factory=list)
    currency: str = "INR"
    total_amount: Decimal
    total_quantity: int


class CartCreateResponse(CartResponse):
    """Returned only when a new guest cart is created; includes the raw token once."""

    token: str
