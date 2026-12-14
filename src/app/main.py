import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.errors import validation_handler
from app.api.history import create_history_router
from app.api.plans import create_settings_and_plans_router
from app.api.providers import create_provider_router
from app.api.roots import create_roots_router
from app.api.routes import create_router
from app.core.config import Settings
from app.core.settings_store import SettingsStore
from app.fs.registry import RootRegistry
from app.history.store import HistoryStore
from app.plans.store import PlanStore
from app.providers.cache import ProviderCache
from app.providers.errors import ProviderError, ProviderNotConfiguredError
from app.providers.jikan import JikanProvider
from app.providers.registry import ProviderRegistry
from app.providers.tmdb import TMDBProvider
from app.providers.tvmaze import TVmazeProvider

settings = Settings.load()
root_registry = RootRegistry(settings.library_roots)
provider_cache = ProviderCache(settings.data_dir)
provider_registry = ProviderRegistry(
    [
        TMDBProvider(settings.tmdb_api_key, settings.tmdb_read_token, provider_cache),
        TVmazeProvider(provider_cache),
        JikanProvider(provider_cache),
    ]
)
settings_store = SettingsStore(settings.data_dir)
plan_store = PlanStore()
history_store = HistoryStore(settings.data_dir)
logger = logging.getLogger("app")
logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    app.state.root_status = {}
    for root in settings.library_roots:
        exists = root.path.is_dir()
        writable = exists and (root.path.stat().st_mode & 0o222) != 0
        app.state.root_status[root.id] = {"exists": exists, "writable": writable}
        if not exists:
            logger.warning(
                "Library root is missing or is not a directory",
                extra={"root_id": root.id, "path": str(root.path)},
            )
        elif not writable:
            logger.warning(
                "Library root is not writable",
                extra={"root_id": root.id, "path": str(root.path)},
            )
    yield


app = FastAPI(
    title="Jellyfin Structure Builder",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(RequestValidationError, validation_handler)  # type: ignore[arg-type]


async def http_exception_handler(request: object, exc: Exception) -> JSONResponse:
    del request
    if not isinstance(exc, StarletteHTTPException):
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Internal server error",
                    "details": {},
                }
            },
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR",
                "message": str(exc.detail),
                "details": {},
            }
        },
    )


app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]


async def provider_not_configured_handler(
    request: object,
    exc: Exception,
) -> JSONResponse:
    del request
    if not isinstance(exc, ProviderNotConfiguredError):
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Internal server error",
                    "details": {},
                }
            },
        )
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "PROVIDER_NOT_CONFIGURED",
                "message": str(exc),
                "details": {},
            }
        },
    )


async def provider_error_handler(request: object, exc: Exception) -> JSONResponse:
    del request
    if not isinstance(exc, ProviderError):
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Internal server error",
                    "details": {},
                }
            },
        )
    return JSONResponse(
        status_code=502,
        content={
            "error": {
                "code": "PROVIDER_ERROR",
                "message": str(exc),
                "details": {},
            }
        },
    )


app.add_exception_handler(ProviderNotConfiguredError, provider_not_configured_handler)
app.add_exception_handler(ProviderError, provider_error_handler)
app.include_router(create_router(settings))
app.include_router(create_roots_router(root_registry))
app.include_router(create_provider_router(provider_registry))
app.include_router(
    create_settings_and_plans_router(
        settings_store,
        root_registry,
        plan_store,
        history_store,
    )
)
app.include_router(create_history_router(history_store, root_registry))


def main() -> None:
    uvicorn.run(app, host=settings.host, port=settings.port)
