from app.core.config import Settings
from app.repositories.health_repository import HealthRepository
from app.schemas.health import HealthResponse


class HealthService:
    """Business logic for reporting application health."""

    def __init__(self, repository: HealthRepository, settings: Settings) -> None:
        self._repository = repository
        self._settings = settings

    def check(self) -> HealthResponse:
        database_ok = self._repository.ping()
        return HealthResponse(
            status="ok" if database_ok else "degraded",
            database="ok" if database_ok else "unavailable",
            version=self._settings.app_version,
            environment=self._settings.app_env,
        )
