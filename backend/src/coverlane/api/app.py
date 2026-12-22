from typing import Literal

from fastapi import FastAPI, Response, status
from pydantic import BaseModel

from coverlane.infrastructure.database import is_database_reachable
from coverlane.logging import configure_logging
from coverlane.settings import ApiSettings, load_api_settings


class HealthResponse(BaseModel):
    status: Literal["ok", "unavailable"]


def create_app() -> FastAPI:
    """Entry point for the web server."""
    return build_app(load_api_settings())


def build_app(settings: ApiSettings) -> FastAPI:
    configure_logging(settings.log_level)
    app = FastAPI(title="Coverlane API")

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
