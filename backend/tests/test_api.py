import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

TOKEN = "t" * 40
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test.db")
os.environ.update(ADMIN_TOKEN=TOKEN, ENABLE_DOCS="true", CORS_ORIGINS="http://localhost:3000")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import security
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import AuthSession, Credential

ADMIN = {"X-Admin-Token": TOKEN}
ITEM = dict(name="Футболка", size="M", color="Чёрный", type="Унисекс",
            article="TSH-BLK-M", price="1990.00", count=10)
USER = dict(name="Иван", telephone="+79990001122", email="ivan@example.com", password="secret-pass-1")


@pytest.fixture
def c():
    Base.metadata.drop_all(engine)
    for limiter in (security.login_limiter, security.register_limiter,
                    security.order_limiter, security.admin_limiter):
        limiter.hits.clear()
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def make_item(c, **kw):
    r = c.post("/clothes", json={**ITEM, **kw}, headers=ADMIN)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def make_user(c, email=USER["email"]):
    assert c.post("/accounts", json={**USER, "email": email}).status_code == 201
    r = c.post("/auth/login", json={"email": email, "password": USER["password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def order(c, headers, cid, count):
    return c.post("/orders", json={"items": [{"clothes_id": cid, "count": count}]}, headers=headers)


def test_main_flow(c):
    assert c.get("/health").json() == {"status": 200}
    assert c.get("/docs").status_code == 200
    assert c.post("/clothes", json=ITEM).status_code == 403
    cid = make_item(c)
    r = c.post("/clothes", json=ITEM, headers=ADMIN)
    assert r.status_code == 400 and "article" in r.json()["message"]
    assert c.get("/clothes/by-article/TSH-BLK-M").json()["id"] == cid
    assert c.get("/clothes/by-article/XXX").status_code == 404
    assert c.get("/clothes/abc").status_code == 400

    h, h2 = make_user(c), make_user(c, "other@example.com")
    assert order(c, {}, cid, 1).status_code == 401
    assert order(c, h, cid, 0).status_code == 400
    assert order(c, h, str(uuid.uuid4()), 1).status_code == 404
    r = c.post("/orders", json={"items": [{"clothes_id": cid, "count": 2, "price": 1}],
                                "total_amount": 1}, headers=h)
    assert r.status_code == 201 and r.json()["order"]["total_amount"] == "3980.00", r.text
    oid = r.json()["order"]["id"]
    assert c.get(f"/clothes/{cid}").json()["count"] == 8
    assert c.get(f"/orders/{oid}", headers=h).status_code == 200
    assert c.get(f"/orders/{oid}", headers=h2).status_code == 403
    assert order(c, h, cid, 50).status_code == 409
    assert c.get(f"/clothes/{cid}").json()["count"] == 0
    assert c.patch(f"/clothes/{cid}", json={"count": 5}, headers=ADMIN).json()["count"] == 5
    assert c.delete(f"/clothes/{cid}", headers=ADMIN).status_code == 400
    free = make_item(c, article="FREE")
    assert c.delete(f"/clothes/{free}", headers=ADMIN).status_code == 200


def test_auth(c):
    h = make_user(c)
    assert c.post("/accounts", json={**USER, "email": "IVAN@example.com"}).status_code == 400
    assert c.post("/auth/login", json={"email": USER["email"], "password": "wrong-pass"}).status_code == 401
    assert c.post("/auth/login", json={"email": "no@example.com", "password": "wrong-pass"}).status_code == 401
    with SessionLocal() as db:  # в БД нет ни паролей, ни токенов в открытом виде
        assert USER["password"] not in db.scalar(select(Credential.password_hash))
        assert db.scalar(select(AuthSession.token_hash)) not in h["Authorization"]
    cid = make_item(c)
    with SessionLocal() as db:
        account_id = str(db.scalar(select(Credential.account_id)))
    assert order(c, {"X-Account-Id": account_id}, cid, 1).status_code == 401
    assert c.post("/auth/logout", headers=h).status_code == 200
    assert order(c, h, cid, 1).status_code == 401
    h = {"Authorization": "Bearer " + c.post("/auth/login", json={
        "email": USER["email"], "password": USER["password"]}).json()["access_token"]}
    with SessionLocal() as db:
        db.scalar(select(AuthSession)).expires_at = security.utcnow() - timedelta(seconds=1)
        db.commit()
    assert order(c, h, cid, 1).status_code == 401


def test_bad_input_never_500(c):
    cid = make_item(c)
    h = make_user(c)
    for kw in ({"count": 10**12}, {"name": "a\x00"}, {"name": "   "}, {"price": "NaN"}):
        assert c.post("/clothes", json={**ITEM, "article": "Z", **kw}, headers=ADMIN).status_code == 400, kw
    r = c.post("/clothes", content=b'{"name":"\\ud800"}',
               headers={**ADMIN, "Content-Type": "application/json"})
    assert r.status_code == 400
    for url in ("/clothes?name=%00", "/clothes?offset=" + "9" * 30, "/clothes/by-article/%00"):
        assert c.get(url).status_code == 400, url
    assert c.get("/clothes", params={"name": "%"}).json() == []
    assert c.patch(f"/clothes/{cid}", json={"name": None}, headers=ADMIN).status_code == 400
    assert c.post("/clothes", json={}, headers={"X-Admin-Token": "ы".encode()}).status_code == 403
    expensive = make_item(c, article="VIP", price="9999999999")
    assert order(c, h, expensive, 1000).status_code == 400
    dup = [{"clothes_id": cid, "count": 1000}] * 2
    assert c.post("/orders", json={"items": dup}, headers=h).status_code == 400
    assert c.post("/orders", json={"items": dup * 30}, headers=h).status_code == 400
    r = c.put("/health")
    assert r.status_code == 405 and r.json()["status"] == 405


def test_protection(c, monkeypatch):
    origin = {"Origin": "http://localhost:3000"}
    assert c.post("/accounts", content=b"x" * 70_000).status_code == 413
    assert c.post("/accounts", content=iter([b"x" * 40_000] * 2)).status_code == 413  # chunked
    assert "access-control-allow-origin" not in c.get("/clothes", headers={"Origin": "http://evil.com"}).headers
    assert c.get("/health").headers["x-content-type-options"] == "nosniff"

    def boom(*a, **k):
        raise RuntimeError("secret detail")

    monkeypatch.setattr("app.routers.orders.calculate_total", boom)
    r = order(c, {**make_user(c), **origin}, make_item(c), 1)
    assert r.status_code == 500 and "secret" not in r.text
    assert r.headers["access-control-allow-origin"] == origin["Origin"]

    codes = [c.post("/auth/login", json={"email": "x@example.com", "password": "12345678"}).status_code
             for _ in range(12)]
    assert 429 in codes
    assert 429 in [c.post("/clothes", json=ITEM).status_code for _ in range(12)]
    assert c.post("/clothes", json={**ITEM, "article": "OK"}, headers=ADMIN).status_code == 201


@pytest.mark.skipif(not os.environ["DATABASE_URL"].startswith("postgresql"), reason="нужен PostgreSQL")
def test_concurrent_orders(c):
    a, b = make_item(c, article="A", count=10), make_item(c, article="B", count=10)
    h = make_user(c)

    def buy(i):
        ids = [a, b] if i % 2 else [b, a]
        return c.post("/orders", json={"items": [{"clothes_id": x, "count": 1} for x in ids]},
                      headers=h).status_code

    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(buy, range(16)))
    assert codes.count(201) == 10 and codes.count(409) == 6, codes
    assert c.get(f"/clothes/{a}").json()["count"] == 0
