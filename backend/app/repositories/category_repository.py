from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category


class CategoryRepository:
    """Database access for catalog categories."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_active(self) -> list[Category]:
        """Return active categories ordered by name."""
        stmt = (
            select(Category)
            .where(Category.is_active.is_(True))
            .order_by(Category.name.asc())
        )
        return list(self._session.scalars(stmt).all())
