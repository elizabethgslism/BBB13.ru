"""Модели БД — соответствуют таблице БД_для_магазина.xlsx."""
import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (CheckConstraint, DateTime, ForeignKey, Integer, Numeric,
                        String, Text, func)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class OrderStatus(str, enum.Enum):
    New = "New"
    PendingPayment = "PendingPayment"
    Paid = "Paid"
    Shipped = "Shipped"
    Completed = "Completed"
    Cancelled = "Cancelled"


class PaymentStatus(str, enum.Enum):
    Pending = "Pending"
    Paid = "Paid"
    Failed = "Failed"
    Cancelled = "Cancelled"
    Expired = "Expired"


class Clothes(Base):
    """Один вариант товара (фасон + размер + цвет). 3 размера x 2 цвета = 6 строк.

    Связь артикула с id: id (uuid) — внутренний первичный ключ, на него ссылаются
    заказы; article — уникальный человекочитаемый ключ варианта (UNIQUE + индекс),
    по нему фронт/склад ищут товар: GET /clothes/by-article/{article}.
    """
    __tablename__ = "clothes"
    __table_args__ = (
        CheckConstraint("count >= 0", name="ck_clothes_count_nonneg"),
        CheckConstraint("price >= 0", name="ck_clothes_price_nonneg"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), index=True)
    size: Mapped[str] = mapped_column(String(20))
    color: Mapped[str] = mapped_column(String(50))
    type: Mapped[str] = mapped_column(String(20))
    article: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    count: Mapped[int] = mapped_column(Integer, default=0)


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    telephone: Mapped[str] = mapped_column(String(30))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)

    orders: Mapped[list["Order"]] = relationship(back_populates="account")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default=OrderStatus.New.value)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    account: Mapped[Account] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship(back_populates="order")


class OrderItem(Base):
    """Позиция заказа. Название/цена/артикул копируются на момент заказа."""
    __tablename__ = "order_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), index=True)
    clothes_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clothes.id"))
    count: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    article: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(150))
    size: Mapped[str] = mapped_column(String(20))
    color: Mapped[str] = mapped_column(String(50))

    order: Mapped[Order] = relationship(back_populates="items")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), index=True)
    provider: Mapped[str] = mapped_column(String(50))
    payment_method: Mapped[str] = mapped_column(String(30))
    provider_payment_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default=PaymentStatus.Pending.value)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="RUB")
    payment_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    qr_code_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    paid_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    update_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    order: Mapped[Order] = relationship(back_populates="payments")


class Credential(Base):
    """Пароль аккаунта (только хеш). Отдельная таблица: accounts не меняется."""
    __tablename__ = "credentials"

    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(200))


class AuthSession(Base):
    """Сессия входа. Хранится SHA-256 токена, сам токен в БД не попадает."""
    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)  # UTC
