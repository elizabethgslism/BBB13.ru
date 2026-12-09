import uuid

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_admin
from ..errors import AppError, message_for
from ..models import Clothes, OrderItem
from ..schemas import ApiResponse, ClothesCreate, ClothesOut, ClothesUpdate

router = APIRouter(prefix="/clothes", tags=["Каталог"])

NO_NUL = r"^[^\x00]*$"


@router.get("", response_model=list[ClothesOut], summary="Список товаров/вариантов")
def list_clothes(
    name: str | None = Query(None, max_length=150, pattern=NO_NUL),
    type: str | None = Query(None, max_length=20, pattern=NO_NUL),
    size: str | None = Query(None, max_length=20, pattern=NO_NUL),
    color: str | None = Query(None, max_length=50, pattern=NO_NUL),
    in_stock: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=100_000),
    db: Session = Depends(get_db),
):
    q = select(Clothes)
    if name:
        q = q.where(Clothes.name.icontains(name, autoescape=True))  # % и _ — обычные символы
    if type:
        q = q.where(Clothes.type == type)
    if size:
        q = q.where(Clothes.size == size)
    if color:
        q = q.where(Clothes.color == color)
    if in_stock:
        q = q.where(Clothes.count > 0)
    q = q.order_by(Clothes.name, Clothes.article).limit(limit).offset(offset)
    return db.scalars(q).all()


@router.get("/by-article/{article}", response_model=ClothesOut, summary="Найти вариант по артикулу")
def get_by_article(article: str = Path(max_length=50, pattern=NO_NUL),
                   *, db: Session = Depends(get_db)):
    item = db.scalar(select(Clothes).where(Clothes.article == article))
    if item is None:
        raise AppError(404)
    return item


@router.get("/{clothes_id}", response_model=ClothesOut, summary="Получить вариант по id")
def get_clothes(clothes_id: uuid.UUID, db: Session = Depends(get_db)):
    item = db.get(Clothes, clothes_id)
    if item is None:
        raise AppError(404)
    return item


@router.post("", response_model=ClothesOut, status_code=201, dependencies=[Depends(require_admin)],
             summary="Добавить вариант (админ)")
def create_clothes(data: ClothesCreate, db: Session = Depends(get_db)):
    item = Clothes(**data.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(400, field="article")  # артикул должен быть уникальным
    return item


@router.patch("/{clothes_id}", response_model=ClothesOut, dependencies=[Depends(require_admin)],
              summary="Изменить вариант (админ)")
def update_clothes(clothes_id: uuid.UUID, data: ClothesUpdate, db: Session = Depends(get_db)):
    item = db.get(Clothes, clothes_id, with_for_update=True)  # не пересекаться с заказами
    if item is None:
        raise AppError(404)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(400, field="article")
    return item


@router.delete("/{clothes_id}", response_model=ApiResponse, dependencies=[Depends(require_admin)],
               summary="Удалить вариант (админ)")
def delete_clothes(clothes_id: uuid.UUID, db: Session = Depends(get_db)):
    item = db.get(Clothes, clothes_id, with_for_update=True)
    if item is None:
        raise AppError(404)
    # товар, который уже есть в заказах, удалять нельзя (история заказов)
    if db.scalar(select(OrderItem.id).where(OrderItem.clothes_id == clothes_id).limit(1)):
        raise AppError(400, field="id")
    db.delete(item)
    try:
        db.commit()
    except IntegrityError:  # заказ появился между проверкой и удалением
        db.rollback()
        raise AppError(400, field="id")
    return {"status": 200, "message": message_for(200)}
