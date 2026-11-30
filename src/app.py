from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI

from .api.errors import register_error_handlers
from src.api.health import router as health_router
from src.api.rest.register import register_v1_routes
from src.utils.db_manager import ensure_database_connection


class AppFactory:
    API_MAPPING: dict[Literal["v1"], Callable[[FastAPI], FastAPI]] = {
        "v1": register_v1_routes
    }

    def __init__(self) -> None:
        """Create the application and register its handlers and routes."""
        self.app = FastAPI(title="RideShare", openapi_url=None, lifespan=self.lifespan)
        register_error_handlers(self.app)
        self.register_routes()

    @asynccontextmanager
    async def lifespan(self, _app: FastAPI) -> AsyncGenerator[None, None]:
        """Check the database connection during application startup."""
        await ensure_database_connection()
        yield

    def create(self) -> FastAPI:
        """Return the configured application."""
        return self.app

    def register_routes(self) -> None:
        """Register versioned routes and the health endpoint."""
        for register_func in self.API_MAPPING.values():
            register_func(self.app)
        self.app.include_router(health_router)


app = AppFactory().create()
