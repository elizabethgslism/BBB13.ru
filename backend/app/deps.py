import secrets

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .errors import AppError
from .models import Account, AuthSession
from .security import admin_limiter, hash_token, utcnow

bearer = HTTPBearer(auto_error=False, description="Токен из POST /auth/login")


def get_auth_session(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> AuthSession:
    """Нет токена / неизвестен / просрочен -> 401."""
    if creds is None:
        raise AppError(401)
    session = db.get(AuthSession, hash_token(creds.credentials))
    if session is None or session.expires_at <= utcnow():
        raise AppError(401)
    return session


def get_current_account(session: AuthSession = Depends(get_auth_session),
                        db: Session = Depends(get_db)) -> Account:
    account = db.get(Account, session.account_id)
    if account is None:
        raise AppError(401)
    return account


def require_admin(request: Request, x_admin_token: str | None = Header(None)) -> None:
    """Админские запросы (для админ-панели). Неверный/пустой токен -> 403."""
    # сравниваем байты: compare_digest падает на не-ASCII строках
    if not x_admin_token or not secrets.compare_digest(
            x_admin_token.encode(), settings.admin_token.encode()):
        admin_limiter(request)  # защита от перебора
        raise AppError(403)
