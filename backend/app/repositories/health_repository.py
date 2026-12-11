from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


class HealthRepository:
    """Database access for health checks."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def ping(self) -> bool:
        """Return True if the database answers a trivial query."""
        try:
            self._session.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            return False
