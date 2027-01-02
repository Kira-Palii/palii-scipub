import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ..errors import StorageError
from .routes import router

logger = logging.getLogger(__name__)


def storage_is_unavailable(_request: Request, exc: Exception) -> JSONResponse:
    """Збій сховища — це 503, а не 500: клієнту варто спробувати пізніше."""
    logger.error("storage is unavailable: %s", exc)
    return JSONResponse(status_code=503, content={"detail": "сховище тимчасово недоступне"})


def create_app() -> FastAPI:
    """Фабрика застосунку: тест збирає власний екземпляр із власними залежностями."""
    app = FastAPI(
        title="SciPub API",
        version="0.1.0",
        description="Бібліотека наукових публікацій: пошук, перегляд і статистика.",
    )
    app.include_router(router)
    app.add_exception_handler(StorageError, storage_is_unavailable)
    return app


app = create_app()
