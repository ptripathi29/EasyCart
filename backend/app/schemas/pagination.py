from pydantic import BaseModel, Field


class PageMeta(BaseModel):
    """Shared pagination fields for list responses."""

    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total: int = Field(ge=0)
