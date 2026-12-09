from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_auth_session
from ..errors import AppError, message_for
from ..models import Account, AuthSession, Credential
from ..schemas import AccountCreate, AccountOut, ApiResponse, LoginIn, TokenOut
from ..security import (DUMMY_HASH, hash_password, hash_token, login_limiter,
                        new_token, register_limiter, utcnow, verify_password)

router = APIRouter(tags=["Аккаунты"])


def _find_by_email(db: Session, email: str) -> Account | None:
    return db.scalar(select(Account).where(func.lower(Account.email) == email.lower()).limit(1))


@router.post("/accounts", response_model=AccountOut, status_code=201,
             dependencies=[Depends(register_limiter)], summary="Регистрация")
def create_account(data: AccountCreate, db: Session = Depends(get_db)):
    if _find_by_email(db, data.email):
        raise AppError(400, field="email")
    fields = data.model_dump(exclude={"password"})
    fields["email"] = fields["email"].lower()
    account = Account(**fields)
    db.add(account)
    try:
        db.flush()
        db.add(Credential(account_id=account.id, password_hash=hash_password(data.password)))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(400, field="email")
    return account


@router.post("/auth/login", response_model=TokenOut,
             dependencies=[Depends(login_limiter)], summary="Вход")
def login(data: LoginIn, db: Session = Depends(get_db)):
    account = _find_by_email(db, data.email)
    credential = db.get(Credential, account.id) if account else None
    valid = verify_password(data.password, credential.password_hash if credential else DUMMY_HASH)
    if credential is None or not valid:
        raise AppError(401)
    token = new_token()
    ttl = timedelta(hours=settings.session_ttl_hours)
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= utcnow()))  # чистим старые
    db.add(AuthSession(token_hash=hash_token(token), account_id=account.id,
                       expires_at=utcnow() + ttl))
    db.commit()
    return TokenOut(access_token=token, expires_in=int(ttl.total_seconds()))


@router.post("/auth/logout", response_model=ApiResponse, summary="Выход")
def logout(session: AuthSession = Depends(get_auth_session), db: Session = Depends(get_db)):
    db.delete(session)
    db.commit()
    return {"status": 200, "message": message_for(200)}
