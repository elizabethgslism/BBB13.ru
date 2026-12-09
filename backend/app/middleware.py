"""Лимит тела запроса, защитные заголовки, перехват непредвиденных ошибок.

Стоит внутри CORS, поэтому фронт может прочитать и ответы 500/413.
"""
from fastapi.responses import JSONResponse

from .errors import body, log

SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"cache-control", b"no-store"),  # токены и заказы не кешируются
]


class GuardMiddleware:
    def __init__(self, app, max_body_bytes: int):
        self.app = app
        self.max_body = max_body_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        started = False

        async def safe_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                message["headers"] = list(message.get("headers", [])) + SECURITY_HEADERS
            await send(message)

        # читаем тело сами: Content-Length может отсутствовать (chunked)
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > self.max_body:
                return await JSONResponse(body(413), status_code=413)(scope, receive, safe_send)
            chunks.append(chunk)
            more = message.get("more_body", False)

        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": b"".join(chunks), "more_body": False}
            return await receive()

        try:
            await self.app(scope, replay, safe_send)
        except Exception:
            # traceback в лог, пользователю детали не отдаём
            log.exception("Необработанная ошибка: %s %s", scope["method"], scope["path"])
            if started:
                raise
            await JSONResponse(body(500), status_code=500)(scope, receive, safe_send)
