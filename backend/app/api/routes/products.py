from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from app.api.deps import ProductServiceDep
from app.schemas.product import ProductListResponse, ProductRead
from app.services.product_service import ProductNotFoundError

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=ProductListResponse)
def list_products(
    service: ProductServiceDep,
    category: Annotated[
        str | None,
        Query(description="Filter by active category slug"),
    ] = None,
    q: Annotated[
        str | None,
        Query(description="Case-insensitive product name search"),
    ] = None,
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    page_size: Annotated[
        int,
        Query(ge=1, le=50, description="Items per page (default 12, max 50)"),
    ] = 12,
) -> ProductListResponse:
    return service.list_products(
        category=category,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.get("/{slug}", response_model=ProductRead)
def get_product(
    service: ProductServiceDep,
    slug: Annotated[str, Path(min_length=1, max_length=220)],
) -> ProductRead:
    try:
        return service.get_product_by_slug(slug)
    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        ) from exc
