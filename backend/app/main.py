import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.services.media_access import SignedMediaFiles
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import (
    MediaProcessingError,
    ProviderError,
    ServiceConfigurationError,
)
from app.db.session import engine


logger = logging.getLogger(__name__)


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for directory in (
    "videos",
    "audio",
    "uploads",
    "work",
    "temp",
    "outputs",
    "subtitles",
    "thumbnails",
    "previews",
):
    (settings.STORAGE_ROOT / directory).mkdir(parents=True, exist_ok=True)

app.mount(
    "/media",
    SignedMediaFiles(directory=settings.STORAGE_ROOT),
    name="media",
)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.exception_handler(ServiceConfigurationError)
async def service_configuration_error_handler(
    _request: Request,
    error: ServiceConfigurationError,
) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(ProviderError)
async def provider_error_handler(
    _request: Request,
    error: ProviderError,
) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(error)})


@app.exception_handler(MediaProcessingError)
async def media_processing_error_handler(
    _request: Request,
    error: MediaProcessingError,
) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": str(error)})


@app.exception_handler(ValueError)
async def value_error_handler(
    _request: Request,
    error: ValueError,
) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.get("/api/health")
def health_check():
    from app.api.dependencies import get_ffmpeg_service

    database_status = "connected"
    database_error = None
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        database_status = "error"
        database_error = "Database connection failed"
        logger.exception("Database health check failed")

    media_health = get_ffmpeg_service().health()
    status_value = (
        "ok"
        if database_status == "connected" and all(media_health.values())
        else "degraded"
    )
    return {
        "status": status_value,
        "app": settings.APP_NAME,
        "fastapi": {"status": "running"},
        "database": {
            "status": database_status,
            **({"message": database_error} if database_error else {}),
        },
        "ffmpeg": {
            "status": "available" if media_health["ffmpeg"] else "missing"
        },
        "ffprobe": {
            "status": "available" if media_health["ffprobe"] else "missing"
        },
    }


@app.get("/api/health/database")
def database_health_check():
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT current_database(), current_user")
            )

            row = result.fetchone()

        return {
            "status": "ok",
            "database": row[0],
            "user": row[1],
        }

    except Exception:
        logger.exception("Database detail health check failed")
        return {
            "status": "error",
            "message": "Database connection failed",
        }
