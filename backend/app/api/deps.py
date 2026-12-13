from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.repositories.cart_repository import CartRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.health_repository import HealthRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.product_repository import ProductRepository
from app.services.cart_service import CartService
from app.services.category_service import CategoryService
from app.services.checkout_service import CheckoutService
from app.services.health_service import HealthService
from app.services.order_service import OrderService
from app.services.product_service import ProductService

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_health_service(db: DbSession, settings: AppSettings) -> HealthService:
    return HealthService(HealthRepository(db), settings)


def get_category_service(db: DbSession) -> CategoryService:
    return CategoryService(CategoryRepository(db))


def get_product_service(db: DbSession) -> ProductService:
    return ProductService(ProductRepository(db))


def get_cart_service(db: DbSession) -> CartService:
    return CartService(db, CartRepository(db), ProductRepository(db))


def get_checkout_service(db: DbSession) -> CheckoutService:
    return CheckoutService(
        db,
        CartRepository(db),
        ProductRepository(db),
        OrderRepository(db),
    )


def get_order_service(db: DbSession) -> OrderService:
    return OrderService(OrderRepository(db))


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]
ProductServiceDep = Annotated[ProductService, Depends(get_product_service)]
CartServiceDep = Annotated[CartService, Depends(get_cart_service)]
CheckoutServiceDep = Annotated[CheckoutService, Depends(get_checkout_service)]
OrderServiceDep = Annotated[OrderService, Depends(get_order_service)]
