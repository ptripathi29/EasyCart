import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class HealthRepository:
    """Database access for health checks."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def ping(self) -> bool:
        """Return True if MySQL answers a trivial query."""
        try:
            self._session.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError as exc:
            # Log only the error class: driver messages can include connection details.
            logger.warning("Database health check failed (%s)", type(exc).__name__)
            return False
