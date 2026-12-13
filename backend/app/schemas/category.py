from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoryRead(BaseModel):
    """Public category payload returned by GET /api/v1/categories."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    created_at: datetime


class CategorySummary(BaseModel):
    """Minimal category info nested inside product responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str


class CategoryListResponse(BaseModel):
    items: list[CategoryRead] = Field(default_factory=list)
