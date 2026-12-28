from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Response, status
from pydantic import BaseModel

from coverlane.api.checks import router as checks_router
from coverlane.api.demo import router as demo_router
from coverlane.api.errors import add_error_handlers
from coverlane.api.organization import router as organization_router
from coverlane.api.requirements import router as requirements_router
from coverlane.api.run_streams import RunStreams
from coverlane.api.vendors import router as vendors_router
from coverlane.infrastructure.access_tokens import AccessTokens
from coverlane.infrastructure.database import create_pool, is_database_reachable
from coverlane.infrastructure.supabase_storage import SupabaseStorage
from coverlane.logging import configure_logging
from coverlane.settings import ApiSettings, load_api_settings

_MAX_CONNECTIONS = 5


class HealthResponse(BaseModel):
    status: Literal["ok", "unavailable"]


def create_app() -> FastAPI:
    """Entry point for the web server."""
    return build_app(load_api_settings())


def build_app(settings: ApiSettings) -> FastAPI:
    configure_logging(settings.log_level)
    pool = create_pool(settings.api_database_url.get_secret_value(), max_size=_MAX_CONNECTIONS)

    storage = SupabaseStorage(
        settings.supabase_url, settings.supabase_secret_key.get_secret_value()
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
        # Does not wait for the database, so the API can start before it.
        with pool, storage:
            yield

    app = FastAPI(title="Coverlane API", lifespan=lifespan)
    app.state.pool = pool
    app.state.storage = storage
    app.state.run_streams = RunStreams()
    app.state.access_tokens = AccessTokens(settings.supabase_url)
    app.state.demo_enabled = settings.demo_enabled
    app.state.break_it_enabled = settings.break_it_enabled
    app.state.uploads_per_day = settings.uploads_per_day
    add_error_handlers(app)
    app.include_router(demo_router)
    app.include_router(organization_router)
    app.include_router(requirements_router)
    app.include_router(vendors_router)
    app.include_router(checks_router)

    @app.get("/alive", include_in_schema=False)
    def get_alive() -> HealthResponse:  # pyright: ignore[reportUnusedFunction]
        """For the host, which would restart us if this failed. That cannot repair a database."""
        return HealthResponse(status="ok")

    @app.get(
        "/health",
        operation_id="getHealth",
        responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
    )
    def get_health(response: Response) -> HealthResponse:  # pyright: ignore[reportUnusedFunction]
        if is_database_reachable(settings.api_database_url.get_secret_value()):
            return HealthResponse(status="ok")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(status="unavailable")

    return app
