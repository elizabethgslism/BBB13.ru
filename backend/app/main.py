import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from . import models  # noqa: F401  (регистрирует модели)
from .config import settings
from .database import Base, engine
from .errors import log, message_for, register_error_handlers
from .middleware import GuardMiddleware
from .routers import auth, clothes, orders


def init_db(attempts: int = 10, delay: float = 2.0) -> None:
    """PostgreSQL в Docker стартует не мгновенно — ждём его."""
    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)  # быстрый старт; позже заменить на Alembic
            return
        except OperationalError:
            if attempt == attempts:
                raise
            log.warning("БД недоступна, попытка %s/%s", attempt, attempts)
            time.sleep(delay)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield
    engine.dispose()  # закрываем все соединения пула


app = FastAPI(
    title="BBB13 Shop API",
    version="0.2.0",
    description="Бэкенд магазина одежды.",
    lifespan=lifespan,
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)

app.add_middleware(GuardMiddleware, max_body_bytes=settings.max_body_bytes)
# Разрешаем фронту ходить на бэк (CORS). Добавлен последним = внешний слой.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=False,  # авторизация через заголовок, cookies не используются
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Admin-Token"],
)

register_error_handlers(app)
app.include_router(auth.router)
app.include_router(clothes.router)
app.include_router(orders.router)


@app.get("/health", tags=["Служебное"])
def health():
    """Проверяет не только процесс, но и связь с БД."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError:
        log.exception("Нет связи с БД")
        return JSONResponse({"status": 503, "message": message_for(500)}, status_code=503)
    return {"status": 200}
