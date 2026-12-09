"""Калькулятор стоимости. Единственное место, где считается сумма заказа.

Фронт присылает только clothes_id и count. Цена всегда берётся из БД,
поэтому подменить сумму через инструменты браузера нельзя.
"""
from decimal import Decimal, ROUND_HALF_UP

from .models import Clothes

CENT = Decimal("0.01")
MAX_TOTAL = Decimal("9999999999.99")  # предел колонки Numeric(12, 2)


def line_total(unit_price: Decimal, count: int) -> Decimal:
    return (Decimal(unit_price) * count).quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_total(lines: list[tuple[Clothes, int]]) -> Decimal:
    """lines: [(вариант товара из БД, количество)]. Скидки/доставку добавлять здесь."""
    total = sum((line_total(c.price, n) for c, n in lines), Decimal("0"))
    return total.quantize(CENT, rounding=ROUND_HALF_UP)
