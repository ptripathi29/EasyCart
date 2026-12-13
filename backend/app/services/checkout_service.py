from datetime import timedelta
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import generate_order_reference, hash_cart_token
from app.models import Order, OrderStatus, Product
from app.repositories.cart_repository import CartRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.order import CheckoutRequest, OrderItemRead, OrderResponse
from app.services.cart_service import (
    CART_TTL_DAYS,
    CartTokenInvalidError,
    CartTokenRequiredError,
    utc_now,
)

MAX_REFERENCE_ATTEMPTS = 5


class CheckoutError(Exception):
    """Base class for checkout domain errors."""


class EmptyCartError(CheckoutError):
    pass


class ProductUnavailableError(CheckoutError):
    def __init__(self, product_id: int) -> None:
        self.product_id = product_id
        super().__init__(f"Product unavailable: {product_id}")


class InsufficientStockError(CheckoutError):
    def __init__(self, product_id: int, available: int) -> None:
        self.product_id = product_id
        self.available = available
        super().__init__(f"Insufficient stock for product {product_id}: {available} available")


class OrderReferenceConflictError(CheckoutError):
    pass


class CheckoutService:
    """Simulated checkout: one atomic transaction, explicit commit/rollback."""

    def __init__(
        self,
        session: Session,
        cart_repository: CartRepository,
        product_repository: ProductRepository,
        order_repository: OrderRepository,
    ) -> None:
        self._session = session
        self._carts = cart_repository
        self._products = product_repository
        self._orders = order_repository

    def checkout(self, token: str | None, request: CheckoutRequest) -> OrderResponse:
        try:
            cart = self._lock_cart(token)
            loaded = self._carts.get_with_items(cart.id)
            if loaded is None or not loaded.items:
                raise EmptyCartError()

            # Lock products in ascending id order after the cart lock (deadlock-safe).
            product_ids = sorted({item.product_id for item in loaded.items})
            locked = self._products.lock_by_ids_ordered(product_ids)

            line_snapshots: list[dict] = []
            total_amount = Decimal("0.00")
            total_quantity = 0

            for item in sorted(loaded.items, key=lambda line: line.product_id):
                product = locked.get(item.product_id)
                self._ensure_sellable(product, item.product_id, item.quantity)

                assert product is not None  # for type checkers; ensured above
                unit_price = Decimal(product.price)
                quantity = item.quantity
                line_total = unit_price * Decimal(quantity)
                line_snapshots.append(
                    {
                        "product_id": product.id,
                        "product_name": product.name,
                        "unit_price": unit_price,
                        "quantity": quantity,
                    }
                )
                total_amount += line_total
                total_quantity += quantity

            order = self._create_order_with_unique_reference(
                request=request,
                total_amount=total_amount,
                items=line_snapshots,
            )

            for snapshot in line_snapshots:
                ok = self._products.decrement_stock(
                    snapshot["product_id"], snapshot["quantity"]
                )
                if not ok:
                    available = locked[snapshot["product_id"]].stock_quantity
                    raise InsufficientStockError(snapshot["product_id"], available)

            # Cart is removed only after order rows and stock updates succeed.
            self._carts.delete_cart(cart.id)

            reference = order.reference
            self._session.commit()
            self._session.expire_all()
        except Exception:
            self._session.rollback()
            raise

        persisted = self._orders.get_by_reference(reference)
        if persisted is None:  # pragma: no cover
            raise CheckoutError("Order missing after commit")
        return self._to_response(persisted)

    def _lock_cart(self, token: str | None):
        cleaned = token.strip() if token and token.strip() else None
        if cleaned is None:
            raise CartTokenRequiredError()
        cart = self._carts.get_by_token_hash_for_update(hash_cart_token(cleaned))
        if cart is None or cart.updated_at < utc_now() - timedelta(days=CART_TTL_DAYS):
            raise CartTokenInvalidError()
        return cart

    @staticmethod
    def _ensure_sellable(
        product: Product | None, product_id: int, quantity: int
    ) -> None:
        if product is None:
            raise ProductUnavailableError(product_id)
        category = product.category
        if not product.is_active or category is None or not category.is_active:
            raise ProductUnavailableError(product_id)
        if product.stock_quantity < quantity:
            raise InsufficientStockError(product_id, product.stock_quantity)

    def _create_order_with_unique_reference(
        self,
        *,
        request: CheckoutRequest,
        total_amount: Decimal,
        items: list[dict],
    ) -> Order:
        last_conflict: IntegrityError | None = None
        for _ in range(MAX_REFERENCE_ATTEMPTS):
            reference = generate_order_reference()
            try:
                with self._session.begin_nested():
                    return self._orders.create(
                        reference=reference,
                        status=OrderStatus.CONFIRMED,
                        customer_name=request.customer_name,
                        customer_email=request.customer_email,
                        customer_phone=request.customer_phone,
                        shipping_address_line1=request.shipping_address_line1,
                        shipping_address_line2=request.shipping_address_line2,
                        shipping_city=request.shipping_city,
                        shipping_state=request.shipping_state,
                        shipping_postal_code=request.shipping_postal_code,
                        shipping_country=request.shipping_country,
                        total_amount=total_amount,
                        items=items,
                    )
            except IntegrityError as exc:
                if not OrderRepository.is_reference_conflict(exc):
                    raise
                last_conflict = exc
        raise OrderReferenceConflictError() from last_conflict

    @staticmethod
    def _to_response(order: Order) -> OrderResponse:
        items = [
            OrderItemRead(
                product_id=item.product_id,
                product_name=item.product_name,
                unit_price=Decimal(item.unit_price),
                quantity=item.quantity,
                line_total=Decimal(item.unit_price) * Decimal(item.quantity),
            )
            for item in order.items
        ]
        return OrderResponse(
            reference=order.reference,
            status=order.status.value if hasattr(order.status, "value") else str(order.status),
            currency="INR",
            customer_name=order.customer_name,
            customer_email=order.customer_email,
            customer_phone=order.customer_phone,
            shipping_address_line1=order.shipping_address_line1,
            shipping_address_line2=order.shipping_address_line2,
            shipping_city=order.shipping_city,
            shipping_state=order.shipping_state,
            shipping_postal_code=order.shipping_postal_code,
            shipping_country=order.shipping_country,
            total_amount=Decimal(order.total_amount),
            total_quantity=sum(item.quantity for item in items),
            created_at=order.created_at,
            items=items,
        )
