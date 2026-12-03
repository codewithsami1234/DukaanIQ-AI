import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import assert_production_config, get_settings
from app.core.errors import AppError
from app.db.session import prepare_runtime, shutdown_runtime

logger = logging.getLogger("dukaaniq")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    assert_production_config(settings)
    prepare_runtime()
    logger.info("API startup finished. This process does not migrate or rewrite database rows.")
    if settings.app_env.strip().lower() != "production" and not settings.jwt_secret.strip():
        logger.warning("JWT_SECRET is not set. Login sessions will reset when the server restarts.")
    yield
    shutdown_runtime()


def create_app() -> FastAPI:
    settings = get_settings()
    production = settings.app_env.strip().lower() == "production"
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
        debug=False,
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        content = {"detail": exc.message}
        if exc.extra:
            content.update(exc.extra)
        return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        messages = []
        for error in exc.errors():
            location = ".".join(str(part) for part in error.get("loc", []) if part != "body")
            message = error.get("msg", "Invalid value")
            messages.append(f"{location}: {message}" if location else message)
        return JSONResponse(status_code=422, content={"detail": "; ".join(messages) or "Invalid input"})

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, (HTTPException, AppError)):
            raise exc
        logger.error("Unhandled error on %s (%s)", request.url.path, type(exc).__name__)
        return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})

    return app


app = create_app()
