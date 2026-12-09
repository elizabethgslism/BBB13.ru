import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import (AfterValidator, BaseModel, ConfigDict, EmailStr, Field,
                      StringConstraints, model_validator)

MAX_STOCK = 1_000_000


def _storable(v: str) -> str:
    """PostgreSQL не принимает NUL и непарные суррогаты (иначе 500)."""
    if "\x00" in v:
        raise ValueError("недопустимый символ")
    v.encode("utf-8")
    return v


def text(max_length: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length),
                     AfterValidator(_storable)]


Password = Annotated[str, StringConstraints(min_length=8, max_length=128), AfterValidator(_storable)]


class ClothesBase(BaseModel):
    name: text(150) = Field(examples=["Футболка"])
    size: text(20) = Field(examples=["M"])
    color: text(50) = Field(examples=["Чёрный"])
    type: text(20) = Field(examples=["Мужское"], description="Мужское / Женское / Унисекс")
    article: text(50) = Field(examples=["TSH-BLK-M"])
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2, examples=["1990.00"])
    count: int = Field(ge=0, le=MAX_STOCK, examples=[10], description="Остаток на складе")


class ClothesCreate(ClothesBase):
    pass


class ClothesUpdate(BaseModel):
    name: text(150) | None = None
    size: text(20) | None = None
    color: text(50) | None = None
    type: text(20) | None = None
    article: text(50) | None = None
    price: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    count: int | None = Field(None, ge=0, le=MAX_STOCK)

    @model_validator(mode="before")
    @classmethod
    def _no_nulls(cls, data):
        # поле можно не присылать, но нельзя обнулить через null
        if isinstance(data, dict):
            for key, value in data.items():
                if value is None and key in cls.model_fields:
                    raise ValueError(f"{key} не может быть null")
        return data


class ClothesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    size: str
    color: str
    type: str
    article: str
    price: Decimal
    count: int


class AccountCreate(BaseModel):
    name: text(200)
    telephone: text(30)
    email: EmailStr
    gender: text(20) | None = None
    password: Password


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    telephone: str
    email: str
    gender: str | None


class LoginIn(BaseModel):
    email: EmailStr
    password: Password


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class OrderItemIn(BaseModel):
    clothes_id: uuid.UUID
    count: int = Field(ge=1, le=1000)


class OrderCreate(BaseModel):
    """Цену и сумму фронт НЕ присылает — их считает бэкенд."""
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    clothes_id: uuid.UUID
    article: str
    name: str
    size: str
    color: str
    count: int
    unit_price: Decimal


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    account_id: uuid.UUID
    status: str
    total_amount: Decimal
    created_date: datetime
    items: list[OrderItemOut]


class ApiResponse(BaseModel):
    """Единый формат ответа с сообщением для пользователя."""
    status: int
    message: str


class OrderResponse(ApiResponse):
    order: OrderOut
