from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.repositories.health_repository import HealthRepository
from app.services.health_service import HealthService

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_health_service(db: DbSession, settings: AppSettings) -> HealthService:
    return HealthService(HealthRepository(db), settings)


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
