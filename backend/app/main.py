from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.rate_limit import RateLimiter, RateLimitMiddleware
from app.db.session import dispose_engine


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Schema is managed by Alembic migrations (alembic upgrade head), not created here.
    yield
    dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API application.

    Pass ``settings`` in tests to avoid relying on the process-wide ``get_settings`` cache.
    Documentation routes are enabled only when ``settings.docs_enabled`` is true
    (``APP_ENV`` of ``development`` or ``test``).
    """
    resolved = settings if settings is not None else get_settings()

    docs_url = "/docs" if resolved.docs_enabled else None
    redoc_url = "/redoc" if resolved.docs_enabled else None
    openapi_url = "/openapi.json" if resolved.docs_enabled else None

    app = FastAPI(
        title=resolved.app_name,
        version=resolved.app_version,
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
    )

    limiter = RateLimiter()
    app.state.settings = resolved
    app.state.rate_limiter = limiter

    # Middleware order: last added runs first on the request.
    # Flow: CORS → TrustedHost → RateLimit → routes
    app.add_middleware(RateLimitMiddleware, settings=resolved, limiter=limiter)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=resolved.allowed_hosts_list)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins_list,
        # Only methods used by EasyCart routes (no PUT endpoints exist).
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Cart-Token"],
        expose_headers=["X-Cart-Token"],
    )
    app.include_router(api_router)
    return app


app = create_app()
