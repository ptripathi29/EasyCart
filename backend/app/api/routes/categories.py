from fastapi import APIRouter

from app.api.deps import CategoryServiceDep
from app.schemas.category import CategoryListResponse

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=CategoryListResponse)
def list_categories(service: CategoryServiceDep) -> CategoryListResponse:
    return service.list_categories()
