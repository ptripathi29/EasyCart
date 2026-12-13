from decimal import Decimal

from app.models import Order
from app.repositories.order_repository import OrderRepository
from app.schemas.order import OrderItemRead, PublicOrderResponse


class OrderNotFoundError(Exception):
    """Raised when no order exists for the given public reference."""


class OrderService:
    """Read-only order lookups by public reference (no customer/shipping PII)."""

    def __init__(self, repository: OrderRepository) -> None:
        self._repository = repository

    def get_by_reference(self, reference: str) -> PublicOrderResponse:
        order = self._repository.get_by_reference(reference)
        if order is None:
            raise OrderNotFoundError(reference)
        return self._to_public_response(order)

    @staticmethod
    def _to_public_response(order: Order) -> PublicOrderResponse:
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
        return PublicOrderResponse(
            reference=order.reference,
            status=order.status.value if hasattr(order.status, "value") else str(order.status),
            currency="INR",
            total_amount=Decimal(order.total_amount),
            total_quantity=sum(item.quantity for item in items),
            created_at=order.created_at,
            items=items,
        )
