from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryListResponse, CategoryRead


class CategoryService:
    """Business logic for catalog category reads."""

    def __init__(self, repository: CategoryRepository) -> None:
        self._repository = repository

    def list_categories(self) -> CategoryListResponse:
        categories = self._repository.list_active()
        return CategoryListResponse(
            items=[CategoryRead.model_validate(category) for category in categories]
        )
