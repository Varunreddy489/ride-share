from types import ModuleType

from fastapi import FastAPI

from src.api.rest.v1 import auth, driver, user


API_PREFIX = "/api"


def _register(version_prefix: str, modules: list[ModuleType], app: FastAPI) -> FastAPI:
    """Register module routers under the given API version."""
    for module in modules:
        app.include_router(module.router, prefix=f"{API_PREFIX}{version_prefix}")
    return app


def register_v1_routes(app: FastAPI) -> FastAPI:
    """Register the version-one API routes."""
    v1_modules: list[ModuleType] = [user, auth, driver]
    return _register("/v1", v1_modules, app)
