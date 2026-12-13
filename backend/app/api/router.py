from fastapi import APIRouter

from app.api.routes import cart, categories, checkout, health, orders, products

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)

v1_router = APIRouter(prefix="/v1")
v1_router.include_router(categories.router)
v1_router.include_router(products.router)
v1_router.include_router(cart.router)
v1_router.include_router(checkout.router)
v1_router.include_router(orders.router)
api_router.include_router(v1_router)
