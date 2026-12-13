from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Path, Response, status

from app.api.deps import CartServiceDep
from app.schemas.cart import (
    AddCartItemRequest,
    CartCreateResponse,
    CartResponse,
    UpdateCartItemRequest,
)
from app.services.cart_service import (
    CART_TOKEN_HEADER,
    CartItemNotFoundError,
    CartProductNotFoundError,
    CartTokenInvalidError,
    CartTokenRequiredError,
    InsufficientStockError,
)

router = APIRouter(prefix="/cart", tags=["cart"])


def _token_required_http() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Cart token required",
    )


def _token_invalid_http() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid cart token",
    )


def _map_cart_errors(exc: Exception) -> HTTPException | None:
    if isinstance(exc, CartTokenRequiredError):
        return _token_required_http()
    if isinstance(exc, CartTokenInvalidError):
        return _token_invalid_http()
    if isinstance(exc, CartProductNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )
    if isinstance(exc, CartItemNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found",
        )
    if isinstance(exc, InsufficientStockError):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Insufficient stock: {exc.available} available",
        )
    return None


@router.post("", response_model=CartResponse | CartCreateResponse)
def create_or_get_cart(
    service: CartServiceDep,
    response: Response,
    x_cart_token: Annotated[str | None, Header(alias=CART_TOKEN_HEADER)] = None,
) -> CartResponse | CartCreateResponse:
    try:
        result = service.create_or_get(x_cart_token)
    except CartTokenInvalidError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid cart token",
        ) from exc

    if isinstance(result, CartCreateResponse):
        response.status_code = status.HTTP_201_CREATED
        response.headers[CART_TOKEN_HEADER] = result.token
    else:
        response.status_code = status.HTTP_200_OK
    return result


@router.get("", response_model=CartResponse)
def get_cart(
    service: CartServiceDep,
    x_cart_token: Annotated[str | None, Header(alias=CART_TOKEN_HEADER)] = None,
) -> CartResponse:
    try:
        return service.get_cart(x_cart_token)
    except Exception as exc:
        mapped = _map_cart_errors(exc)
        if mapped is not None:
            raise mapped from exc
        raise


@router.post("/items", response_model=CartResponse)
def add_cart_item(
    body: AddCartItemRequest,
    service: CartServiceDep,
    x_cart_token: Annotated[str | None, Header(alias=CART_TOKEN_HEADER)] = None,
) -> CartResponse:
    try:
        return service.add_item(x_cart_token, body.product_id, body.quantity)
    except Exception as exc:
        mapped = _map_cart_errors(exc)
        if mapped is not None:
            raise mapped from exc
        raise


@router.patch("/items/{product_id}", response_model=CartResponse)
def update_cart_item(
    body: UpdateCartItemRequest,
    service: CartServiceDep,
    product_id: Annotated[int, Path(ge=1)],
    x_cart_token: Annotated[str | None, Header(alias=CART_TOKEN_HEADER)] = None,
) -> CartResponse:
    try:
        return service.set_item_quantity(x_cart_token, product_id, body.quantity)
    except Exception as exc:
        mapped = _map_cart_errors(exc)
        if mapped is not None:
            raise mapped from exc
        raise


@router.delete("/items/{product_id}", response_model=CartResponse)
def remove_cart_item(
    service: CartServiceDep,
    product_id: Annotated[int, Path(ge=1)],
    x_cart_token: Annotated[str | None, Header(alias=CART_TOKEN_HEADER)] = None,
) -> CartResponse:
    try:
        return service.remove_item(x_cart_token, product_id)
    except Exception as exc:
        mapped = _map_cart_errors(exc)
        if mapped is not None:
            raise mapped from exc
        raise


@router.delete("", response_model=CartResponse)
def clear_cart(
    service: CartServiceDep,
    x_cart_token: Annotated[str | None, Header(alias=CART_TOKEN_HEADER)] = None,
) -> CartResponse:
    try:
        return service.clear_cart(x_cart_token)
    except Exception as exc:
        mapped = _map_cart_errors(exc)
        if mapped is not None:
            raise mapped from exc
        raise
