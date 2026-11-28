import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import assert_production_config, get_settings
from app.core.errors import AppError
from app.db.session import init_db

logger = logging.getLogger("dukaaniq")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    assert_production_config(settings)
    init_db()
    if settings.app_env.strip().lower() != "production" and not settings.jwt_secret.strip():
        logger.warning("JWT_SECRET is not set. Login sessions will reset when the server restarts.")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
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
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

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
        logger.exception("Unhandled error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})

    return app


app = create_app()
