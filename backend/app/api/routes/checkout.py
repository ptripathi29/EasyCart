from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Response, status

from app.api.deps import CheckoutServiceDep
from app.schemas.order import CheckoutRequest, OrderResponse
from app.services.cart_service import (
    CART_TOKEN_HEADER,
    CartTokenInvalidError,
    CartTokenRequiredError,
)
from app.services.checkout_service import (
    EmptyCartError,
    InsufficientStockError,
    OrderReferenceConflictError,
    ProductUnavailableError,
)

router = APIRouter(tags=["checkout"])


@router.post("/checkout", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def checkout(
    body: CheckoutRequest,
    service: CheckoutServiceDep,
    response: Response,
    x_cart_token: Annotated[str | None, Header(alias=CART_TOKEN_HEADER)] = None,
) -> OrderResponse:
    try:
        result = service.checkout(x_cart_token, body)
    except CartTokenRequiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cart token required",
        ) from exc
    except CartTokenInvalidError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid cart token",
        ) from exc
    except EmptyCartError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart is empty",
        ) from exc
    except ProductUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product unavailable",
        ) from exc
    except InsufficientStockError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Insufficient stock: {exc.available} available",
        ) from exc
    except OrderReferenceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not allocate order reference",
        ) from exc

    response.status_code = status.HTTP_201_CREATED
    return result
