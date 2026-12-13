from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import Order, OrderItem, OrderStatus


class OrderRepository:
    """Database access for orders and order lines."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        reference: str,
        status: OrderStatus,
        customer_name: str,
        customer_email: str,
        customer_phone: str | None,
        shipping_address_line1: str,
        shipping_address_line2: str | None,
        shipping_city: str,
        shipping_state: str | None,
        shipping_postal_code: str,
        shipping_country: str,
        total_amount: Decimal,
        items: list[dict],
    ) -> Order:
        """Insert an order and its snapshot lines. Caller owns the surrounding transaction."""
        order = Order(
            reference=reference,
            status=status,
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
            shipping_address_line1=shipping_address_line1,
            shipping_address_line2=shipping_address_line2,
            shipping_city=shipping_city,
            shipping_state=shipping_state,
            shipping_postal_code=shipping_postal_code,
            shipping_country=shipping_country,
            total_amount=total_amount,
        )
        self._session.add(order)
        self._session.flush()

        for item in items:
            self._session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=item["product_id"],
                    product_name=item["product_name"],
                    unit_price=item["unit_price"],
                    quantity=item["quantity"],
                )
            )
        self._session.flush()
        return order

    def get_by_reference(self, reference: str) -> Order | None:
        stmt = (
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.reference == reference)
        )
        return self._session.scalars(stmt).first()

    @staticmethod
    def is_reference_conflict(exc: IntegrityError) -> bool:
        """True when MySQL rejected a duplicate orders.reference value."""
        orig = getattr(exc, "orig", None)
        if orig is None:
            return False
        args = getattr(orig, "args", ())
        message = " ".join(str(part) for part in args).lower()
        return "uq_orders_reference" in message or (
            len(args) >= 1 and args[0] == 1062 and "reference" in message
        )
