"""Тестовые данные: python seed.py"""
from app.database import Base, SessionLocal, engine
from app.models import Clothes

Base.metadata.create_all(bind=engine)
sizes, colors = ["S", "M", "L"], [("Чёрный", "BLK"), ("Белый", "WHT")]
with SessionLocal() as db:  # сессия закрывается даже при ошибке
    for s in sizes:
        for color, code in colors:
            art = f"TSH-{code}-{s}"
            if not db.query(Clothes).filter_by(article=art).first():
                db.add(Clothes(name="Футболка", size=s, color=color, type="Унисекс",
                               article=art, price=1990, count=10))
    db.commit()
engine.dispose()
print("ok")
