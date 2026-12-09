import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_account
from ..errors import AppError, message_for
from ..models import Account, Clothes, Order, OrderItem, OrderStatus
from ..pricing import MAX_TOTAL, calculate_total
from ..schemas import OrderCreate, OrderOut, OrderResponse
from ..security import order_limiter

router = APIRouter(tags=["Заказы"])


@router.post(
    "/orders",
    response_model=OrderResponse,
    status_code=201,
    responses={409: {"model": OrderResponse, "description": "Товара не хватает — заказ принят в производство"}},
    summary="Оформить заказ",
)
def create_order(data: OrderCreate, account: Account = Depends(get_current_account),
                 db: Session = Depends(get_db)):
    order_limiter.check(str(account.id))

    # Объединяем дубли одного товара и блокируем строки склада на время транзакции
    wanted: dict[uuid.UUID, int] = {}
    for it in data.items:
        wanted[it.clothes_id] = wanted.get(it.clothes_id, 0) + it.count

    if any(n > 1000 for n in wanted.values()):  # лимит нельзя обойти дублями
        raise AppError(400, field="count")

    # единый порядок блокировки (по id) исключает взаимные блокировки
    rows = db.scalars(
        select(Clothes).where(Clothes.id.in_(wanted.keys())).order_by(Clothes.id).with_for_update()
    ).all()
    by_id = {c.id: c for c in rows}
    if len(by_id) != len(wanted):
        raise AppError(404)

    lines = [(by_id[cid], n) for cid, n in wanted.items()]
    total = calculate_total(lines)  # сумма считается только здесь, из цен в БД
    if total > MAX_TOTAL:
        raise AppError(400, field="count")

    backorder = any(c.count < n for c, n in lines)

    order = Order(account_id=account.id, status=OrderStatus.New.value, total_amount=total)
    for c, n in lines:
        order.items.append(OrderItem(
            clothes_id=c.id, count=n, unit_price=c.price,
            article=c.article, name=c.name, size=c.size, color=c.color,
        ))
        c.count = max(c.count - n, 0)  # остаток не уходит в минус
    db.add(order)
    db.commit()
    db.refresh(order)

    status = 409 if backorder else 201
    payload = {"status": status, "message": message_for(status),
               "order": jsonable_encoder(OrderOut.model_validate(order))}
    return JSONResponse(payload, status_code=status)


@router.get("/orders/{order_id}", response_model=OrderOut, summary="Получить заказ")
def get_order(order_id: uuid.UUID, account: Account = Depends(get_current_account),
              db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None:
        raise AppError(404)
    if order.account_id != account.id:
        raise AppError(403)
    return order
