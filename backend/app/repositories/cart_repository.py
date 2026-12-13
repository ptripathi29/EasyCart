from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.models import Cart, CartItem, Product


class CartRepository:
    """Database access for guest carts and cart lines."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, token_hash: str) -> Cart:
        cart = Cart(token_hash=token_hash)
        self._session.add(cart)
        self._session.flush()
        return cart

    def get_by_token_hash(self, token_hash: str) -> Cart | None:
        stmt = select(Cart).where(Cart.token_hash == token_hash)
        return self._session.scalars(stmt).first()

    def get_by_token_hash_for_update(self, token_hash: str) -> Cart | None:
        """Lock the cart row so concurrent mutations on the same guest cart serialise."""
        stmt = select(Cart).where(Cart.token_hash == token_hash).with_for_update()
        return self._session.scalars(stmt).first()

    def get_with_items(self, cart_id: int) -> Cart | None:
        """Load cart, lines and products in a fixed number of queries (no N+1)."""
        stmt = (
            select(Cart)
            .options(
                selectinload(Cart.items).joinedload(CartItem.product).joinedload(
                    Product.category
                )
            )
            .where(Cart.id == cart_id)
        )
        return self._session.scalars(stmt).first()

    def get_item(self, cart_id: int, product_id: int) -> CartItem | None:
        stmt = select(CartItem).where(
            CartItem.cart_id == cart_id,
            CartItem.product_id == product_id,
        )
        return self._session.scalars(stmt).first()

    def add_item(self, cart_id: int, product_id: int, quantity: int) -> CartItem:
        item = CartItem(cart_id=cart_id, product_id=product_id, quantity=quantity)
        self._session.add(item)
        self._session.flush()
        return item

    def delete_item(self, cart_id: int, product_id: int) -> int:
        result = self._session.execute(
            delete(CartItem).where(
                CartItem.cart_id == cart_id,
                CartItem.product_id == product_id,
            )
        )
        return int(result.rowcount or 0)

    def clear_items(self, cart_id: int) -> None:
        self._session.execute(delete(CartItem).where(CartItem.cart_id == cart_id))

    def delete_cart(self, cart_id: int) -> None:
        """Delete the cart row; cart_items cascade via the FK."""
        self._session.execute(delete(Cart).where(Cart.id == cart_id))

    def touch(self, cart: Cart, when: datetime) -> None:
        """Bump updated_at so the 30-day expiry window resets on activity."""
        cart.updated_at = when
        self._session.flush()
