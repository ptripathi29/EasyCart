from app.repositories.product_repository import ProductRepository
from app.schemas.product import ProductListResponse, ProductRead


class ProductNotFoundError(Exception):
    """Raised when an active product cannot be found for the given slug."""


class ProductService:
    """Business logic for catalog product reads."""

    def __init__(self, repository: ProductRepository) -> None:
        self._repository = repository

    def list_products(
        self,
        *,
        category: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> ProductListResponse:
        category_slug = category.strip() if category and category.strip() else None
        name_query = q.strip() if q and q.strip() else None
        offset = (page - 1) * page_size

        total = self._repository.count_active(
            category_slug=category_slug,
            name_query=name_query,
        )
        products = self._repository.list_active(
            category_slug=category_slug,
            name_query=name_query,
            offset=offset,
            limit=page_size,
        )
        return ProductListResponse(
            items=[ProductRead.model_validate(product) for product in products],
            page=page,
            page_size=page_size,
            total=total,
        )

    def get_product_by_slug(self, slug: str) -> ProductRead:
        product = self._repository.get_active_by_slug(slug)
        if product is None:
            raise ProductNotFoundError(slug)
        return ProductRead.model_validate(product)
