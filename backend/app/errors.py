"""Единая обработка ошибок и статусов. Тексты — как согласовано в команде."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("shop")

MESSAGES = {
    200: "Ваш запрос выполнен. Результаты смотрите в личном кабинете/чате/почте",
    201: "Заказ успешно создан. Скоро сможете хвастаться нашей одеждой",
    400: "Вам нужно корректно заполнить поле {field} и всё получится",
    401: "Для оформления заказа нужно зарегистрироваться. Так же Вы начнёте получать бонусы и скидки",
    403: "Вы можете нам позвонить или написать support@bbb13.ru и мы поможем",
    404: "Какая-то неразбериха. Напишите, пожалуйста нам в чат@bbb13",
    409: "Мы приняли Ваш заказ в работу. Срок изготовления в среднем 15 дней",
    413: "Слишком большой запрос",
    429: "Слишком много запросов. Попробуйте через минуту",
    500: "Технический перерыв. Мы меняемся, чтобы Вам было удобнее",
}


def message_for(status: int, field: str | None = None) -> str:
    return MESSAGES.get(status, "").format(field=field or "")


def body(status: int, field: str | None = None, **extra) -> dict:
    return {"status": status, "message": message_for(status, field), **extra}


class AppError(Exception):
    """Бросается из бизнес-логики: raise AppError(404)."""

    def __init__(self, status: int, field: str | None = None, **extra):
        self.status = status
        self.field = field
        self.extra = extra


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(body(exc.status, exc.field, **exc.extra), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        loc = [str(p) for p in first.get("loc", []) if p not in ("body", "query", "path")]
        field = ".".join(loc) or "запроса"
        return JSONResponse(body(400, field), status_code=400)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        # в теле тот же код, что и в HTTP-ответе (405 не превращается в 500)
        status = exc.status_code
        message = message_for(status if status in MESSAGES else (500 if status >= 500 else 404))
        return JSONResponse({"status": status, "message": message},
                            status_code=status, headers=exc.headers)
