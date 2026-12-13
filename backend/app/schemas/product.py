from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.category import CategorySummary
from app.schemas.pagination import PageMeta


class ProductRead(BaseModel):
    """Public product payload. price stays Decimal (JSON string) — never float."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    price: Decimal
    stock_quantity: int
    image_url: str | None
    created_at: datetime
    category: CategorySummary


class ProductListResponse(PageMeta):
    items: list[ProductRead] = Field(default_factory=list)
