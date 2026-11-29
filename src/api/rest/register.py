from types import ModuleType

from fastapi import FastAPI

from api.rest.v1 import auth


def _register(url_prefix: str, modules: list[ModuleType], app: FastAPI) -> FastAPI:
    for module in modules:
        app.include_router(module.router, prefix=url_prefix)
    return app


def register_v1_routes(app: FastAPI) -> FastAPI:
    v1_modules: list[ModuleType] = [auth]
    return _register("/v1", v1_modules, app)
