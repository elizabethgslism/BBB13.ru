"""Пароли, токены, ограничение частоты запросов."""
import hashlib
import secrets
import threading
import time
from datetime import datetime, timezone

from fastapi import Request

from .errors import AppError

_N, _R, _P = 2**14, 8, 5


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return secrets.compare_digest(_scrypt(password, bytes.fromhex(salt)), bytes.fromhex(digest))


# для несуществующего email тратим столько же времени, сколько для существующего
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RateLimiter:
    """Окно в памяти процесса. При нескольких воркерах лимит нужен ещё на nginx."""

    def __init__(self, limit: int, window: int = 60, max_keys: int = 10_000):
        self.limit, self.window, self.max_keys = limit, window, max_keys
        self.hits: dict[str, tuple[float, int]] = {}
        self.lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self.lock:
            if len(self.hits) >= self.max_keys:  # память не растёт бесконечно
                self.hits = {k: v for k, v in self.hits.items() if now - v[0] < self.window}
                while len(self.hits) >= self.max_keys:
                    del self.hits[next(iter(self.hits))]
            start, count = self.hits.get(key, (now, 0))
            if now - start >= self.window:
                start, count = now, 0
            self.hits[key] = (start, count + 1)
        if count >= self.limit:
            raise AppError(429)

    def __call__(self, request: Request) -> None:
        """Как зависимость FastAPI: лимит по IP клиента."""
        self.check(request.client.host if request.client else "unknown")


login_limiter = RateLimiter(10)
register_limiter = RateLimiter(5)
order_limiter = RateLimiter(20)
admin_limiter = RateLimiter(10)  # только неудачные попытки
