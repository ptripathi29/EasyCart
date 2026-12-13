from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.security import generate_cart_token, hash_cart_token
from app.models import Cart, CartItem, Product
from app.repositories.cart_repository import CartRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.cart import (
    CartCreateResponse,
    CartItemProduct,
    CartItemRead,
    CartResponse,
)

CART_TTL_DAYS = 30
CART_TOKEN_HEADER = "X-Cart-Token"


def utc_now() -> datetime:
    """Naive UTC datetime matching MySQL DATETIME values (connections use time_zone +00:00)."""
    return datetime.now(UTC).replace(tzinfo=None)


class CartError(Exception):
    """Base class for cart domain errors."""


class CartTokenRequiredError(CartError):
    pass


class CartTokenInvalidError(CartError):
    pass


class CartProductNotFoundError(CartError):
    pass


class CartItemNotFoundError(CartError):
    pass


class InsufficientStockError(CartError):
    def __init__(self, available: int) -> None:
        self.available = available
        super().__init__(f"Insufficient stock: {available} available")


class CartService:
    """Guest cart business logic. Mutations commit explicitly; GET paths never write."""

    def __init__(
        self,
        session: Session,
        cart_repository: CartRepository,
        product_repository: ProductRepository,
    ) -> None:
        self._session = session
        self._carts = cart_repository
        self._products = product_repository

    def create_or_get(self, token: str | None) -> CartResponse | CartCreateResponse:
        cleaned = token.strip() if token and token.strip() else None
        if cleaned is None:
            return self._create_cart()
        cart = self._carts.get_by_token_hash(hash_cart_token(cleaned))
        if cart is None or self._is_expired(cart):
            raise CartTokenInvalidError()
        loaded = self._require_loaded(cart.id)
        return self._to_response(loaded)

    def get_cart(self, token: str | None) -> CartResponse:
        cart = self._resolve_readable_cart(token)
        loaded = self._require_loaded(cart.id)
        return self._to_response(loaded)

    def add_item(self, token: str | None, product_id: int, quantity: int) -> CartResponse:
        try:
            cart = self._lock_cart(token)
            product = self._products.get_active_by_id(product_id, for_update=True)
            if product is None:
                raise CartProductNotFoundError()

            existing = self._carts.get_item(cart.id, product_id)
            new_quantity = (existing.quantity if existing else 0) + quantity
            self._ensure_stock(product, new_quantity)

            if existing is None:
                self._carts.add_item(cart.id, product_id, new_quantity)
            else:
                existing.quantity = new_quantity

            self._carts.touch(cart, utc_now())
            self._commit()
        except Exception:
            self._session.rollback()
            raise

        return self.get_cart(token)

    def set_item_quantity(
        self, token: str | None, product_id: int, quantity: int
    ) -> CartResponse:
        try:
            cart = self._lock_cart(token)
            item = self._carts.get_item(cart.id, product_id)
            if item is None:
                raise CartItemNotFoundError()

            product = self._products.get_active_by_id(product_id, for_update=True)
            if product is None:
                raise CartProductNotFoundError()

            self._ensure_stock(product, quantity)
            item.quantity = quantity
            self._carts.touch(cart, utc_now())
            self._commit()
        except Exception:
            self._session.rollback()
            raise

        return self.get_cart(token)

    def remove_item(self, token: str | None, product_id: int) -> CartResponse:
        try:
            cart = self._lock_cart(token)
            deleted = self._carts.delete_item(cart.id, product_id)
            if deleted == 0:
                raise CartItemNotFoundError()
            self._carts.touch(cart, utc_now())
            self._commit()
        except Exception:
            self._session.rollback()
            raise

        return self.get_cart(token)

    def clear_cart(self, token: str | None) -> CartResponse:
        try:
            cart = self._lock_cart(token)
            self._carts.clear_items(cart.id)
            self._carts.touch(cart, utc_now())
            self._commit()
        except Exception:
            self._session.rollback()
            raise

        return self.get_cart(token)

    def _create_cart(self) -> CartCreateResponse:
        raw_token = generate_cart_token()
        try:
            cart = self._carts.create(hash_cart_token(raw_token))
            cart_id = cart.id
            self._carts.touch(cart, utc_now())
            self._commit()
        except Exception:
            self._session.rollback()
            raise

        loaded = self._require_loaded(cart_id)
        response = self._to_response(loaded)
        return CartCreateResponse(**response.model_dump(), token=raw_token)

    def _commit(self) -> None:
        """Persist the mutation and drop cached collections so the next read is fresh."""
        self._session.commit()
        self._session.expire_all()

    def _resolve_readable_cart(self, token: str | None) -> Cart:
        cleaned = token.strip() if token and token.strip() else None
        if cleaned is None:
            raise CartTokenRequiredError()
        cart = self._carts.get_by_token_hash(hash_cart_token(cleaned))
        if cart is None or self._is_expired(cart):
            raise CartTokenInvalidError()
        return cart

    def _lock_cart(self, token: str | None) -> Cart:
        cleaned = token.strip() if token and token.strip() else None
        if cleaned is None:
            raise CartTokenRequiredError()
        cart = self._carts.get_by_token_hash_for_update(hash_cart_token(cleaned))
        if cart is None or self._is_expired(cart):
            raise CartTokenInvalidError()
        return cart

    def _require_loaded(self, cart_id: int) -> Cart:
        loaded = self._carts.get_with_items(cart_id)
        if loaded is None:  # pragma: no cover - cart was just created/locked
            raise CartTokenInvalidError()
        return loaded

    def _is_expired(self, cart: Cart) -> bool:
        return cart.updated_at < utc_now() - timedelta(days=CART_TTL_DAYS)

    @staticmethod
    def _ensure_stock(product: Product, quantity: int) -> None:
        if quantity > product.stock_quantity:
            raise InsufficientStockError(product.stock_quantity)

    def _to_response(self, cart: Cart) -> CartResponse:
        items: list[CartItemRead] = []
        total_amount = Decimal("0.00")
        total_quantity = 0

        for item in cart.items:
            line = self._to_item_read(item)
            items.append(line)
            total_amount += line.line_total
            total_quantity += line.quantity

        return CartResponse(
            id=cart.id,
            items=items,
            currency="INR",
            total_amount=total_amount,
            total_quantity=total_quantity,
        )

    @staticmethod
    def _to_item_read(item: CartItem) -> CartItemRead:
        product = item.product
        category_active = product.category.is_active if product.category is not None else False
        is_available = (
            product.is_active
            and category_active
            and product.stock_quantity >= item.quantity
        )
        unit_price = Decimal(product.price)
        quantity = item.quantity
        line_total = unit_price * Decimal(quantity)
        return CartItemRead(
            product_id=product.id,
            quantity=quantity,
            unit_price=unit_price,
            line_total=line_total,
            product=CartItemProduct(
                id=product.id,
                name=product.name,
                slug=product.slug,
                image_url=product.image_url,
                stock_quantity=product.stock_quantity,
                is_available=is_available,
            ),
        )
