from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from app.api.deps import OrderServiceDep
from app.schemas.order import PublicOrderResponse
from app.services.order_service import OrderNotFoundError

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("/{reference}", response_model=PublicOrderResponse)
def get_order(
    service: OrderServiceDep,
    reference: Annotated[str, Path(min_length=1, max_length=20)],
) -> PublicOrderResponse:
    try:
        return service.get_by_reference(reference)
    except OrderNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        ) from exc
