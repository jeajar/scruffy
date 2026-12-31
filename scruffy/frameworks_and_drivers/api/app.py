"""FastAPI application factory for Scruffy."""

import logging
from contextlib import asynccontextmanager
from importlib.metadata import version as get_version
from pathlib import Path
from typing import Any, cast

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from scruffy.frameworks_and_drivers.api.routes.media import invalidate_media_list_cache
from scruffy.frameworks_and_drivers.api.scheduler import (
    shutdown_scheduler,
    start_scheduler,
)
from scruffy.frameworks_and_drivers.config.settings import settings
from scruffy.frameworks_and_drivers.di.container import Container
from scruffy.frameworks_and_drivers.utils.logging import configure_logging

logger = logging.getLogger(__name__)

# Template directory path (auth pages: plex_login, auth_close)
TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"
STATIC_DIR = Path(__file__).parent.parent.parent / "templates"

# Frontend SPA dist: Docker uses /app/frontend/dist; local dev uses repo/frontend/dist
FRONTEND_DIST = Path("/app/frontend/dist")
if not FRONTEND_DIST.exists():
    FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"


class SpaStaticFiles(StaticFiles):
    """StaticFiles that falls back to index.html for SPA client-side routes."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code == 404 and path != "index.html":
                return await super().get_response("index.html", scope)
            raise


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup/shutdown."""
    logger.info("Starting Scruffy API server")

    # Initialize dependency injection container
    app.state.container = Container(on_media_changed=invalidate_media_list_cache)
    logger.info("Dependency injection container initialized")

    # Start background scheduler (loads schedule jobs from DB)
    start_scheduler(app)

    yield

    # Cleanup on shutdown
    logger.info("Shutting down Scruffy API server")
    shutdown_scheduler(app)
    await app.state.container.aclose()


def _require_secret_key() -> None:
    """Refuse to run with a key anyone could use to forge a session."""
    # The second value was the public default until 0.8.1
    if settings.api_secret_key.strip() in ("", "change-me-in-production"):
        raise RuntimeError(
            "API_SECRET_KEY is not set to a private value. Without one, anyone can "
            "forge a login. Generate one with `openssl rand -hex 32`, set it in the "
            "environment or .env, and restart."
        )


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    _require_secret_key()

    # Configure logging
    configure_logging(
        level=settings.log_level,
        log_file=settings.log_file,
        loki_enabled=settings.loki_enabled,
        loki_url=str(settings.loki_url) if settings.loki_url else None,
        loki_labels=settings.loki_labels,
    )

    app = FastAPI(
        title="Scruffy API",
        description="Media retention management for Seerr",
        version=get_version("scruffy"),
        lifespan=lifespan,
    )

    # Add CORS middleware for frontend development
    if settings.cors_origins:
        app.add_middleware(
            cast(Any, CORSMiddleware),
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        logger.info(
            "CORS middleware configured",
            extra={"origins": settings.cors_origins},
        )

    # Setup Jinja2 templates
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    app.state.templates = templates

    # Mount static files (the app icon)
    app.mount(
        "/static",
        StaticFiles(directory=str(STATIC_DIR)),
        name="static",
    )

    # Import and include routers
    from scruffy.frameworks_and_drivers.api.routes.auth import router as auth_router
    from scruffy.frameworks_and_drivers.api.routes.digest import router as digest_router
    from scruffy.frameworks_and_drivers.api.routes.email_preferences import (
        router as email_preferences_router,
    )
    from scruffy.frameworks_and_drivers.api.routes.extensions import (
        router as extensions_router,
    )
    from scruffy.frameworks_and_drivers.api.routes.health import router as health_router
    from scruffy.frameworks_and_drivers.api.routes.jobs import router as jobs_router
    from scruffy.frameworks_and_drivers.api.routes.media import router as media_router
    from scruffy.frameworks_and_drivers.api.routes.schedules import (
        router as schedules_router,
    )
    from scruffy.frameworks_and_drivers.api.routes.settings import (
        router as settings_router,
    )
    from scruffy.frameworks_and_drivers.api.routes.tasks import router as tasks_router

    app.include_router(auth_router)
    app.include_router(digest_router)
    app.include_router(email_preferences_router)
    app.include_router(extensions_router)
    app.include_router(health_router)
    app.include_router(jobs_router)
    app.include_router(media_router)
    app.include_router(schedules_router)
    app.include_router(settings_router)
    app.include_router(tasks_router, prefix="/api/tasks")

    # Mount frontend SPA at / (last so API/static take precedence)
    if FRONTEND_DIST.exists():
        app.mount(
            "/",
            SpaStaticFiles(directory=str(FRONTEND_DIST), html=True),
            name="spa",
        )
        logger.info("Frontend SPA mounted at /", extra={"path": str(FRONTEND_DIST)})

    logger.info(
        "FastAPI application configured",
        extra={
            "api_host": settings.api_host,
            "api_port": settings.api_port,
        },
    )

    return app


def main():
    """Entry point for running the API server."""
    if not settings.api_enabled:
        logger.warning("API server is disabled in settings")
        return

    app = create_app()

    uvicorn.run(
        app,
        host=settings.api_host,
        port=settings.api_port,
        workers=settings.api_workers,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
