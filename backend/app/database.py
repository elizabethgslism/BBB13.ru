from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

options: dict = {"pool_pre_ping": True, "hide_parameters": True}  # без персональных данных в логах
if settings.database_url.startswith("postgresql"):
    options.update(
        pool_size=5,
        max_overflow=10,
        pool_timeout=10,
        pool_recycle=1800,
        # чтобы зависший запрос/блокировка не занимали соединение бесконечно
        connect_args={
            "connect_timeout": 5,
            "options": "-c statement_timeout=10000 -c lock_timeout=5000"
                       " -c idle_in_transaction_session_timeout=15000",
        },
    )

engine = create_engine(settings.database_url, **options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """Сессия БД на один HTTP-запрос."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
