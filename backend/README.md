# BBB13 Shop API (FastAPI + PostgreSQL)

## Запуск (Python 3.10+)
```bash
cp .env.example .env                 # заполните POSTGRES_PASSWORD, DATABASE_URL, ADMIN_TOKEN
docker compose up -d --wait          # PostgreSQL
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload        # http://localhost:8000
python seed.py                       # тестовые товары (по желанию)
curl http://localhost:8000/health    # {"status":200} = бэкенд видит БД
```
Swagger UI (`/docs`) включается `ENABLE_DOCS=true`.

**Если том `pgdata` уже создан со старым паролем `shop`**, новый пароль из `.env` сам не применится:
`docker compose exec db psql -U shop -d shop -c "\password shop"`

## Связь фронта с бэком
```js
const API = "http://localhost:8000";
const json = { "Content-Type": "application/json" };

// регистрация (пароль 8–128 символов)
await fetch(`${API}/accounts`, { method: "POST", headers: json,
  body: JSON.stringify({ name, telephone, email, password }) });

// вход
const { access_token } = await (await fetch(`${API}/auth/login`, { method: "POST", headers: json,
  body: JSON.stringify({ email, password }) })).json();

// заказ
const r = await fetch(`${API}/orders`, { method: "POST",
  headers: { ...json, Authorization: `Bearer ${access_token}` },
  body: JSON.stringify({ items: [{ clothes_id: "<uuid>", count: 2 }] }) });
showToUser((await r.json()).message);
```
Выход: `POST /auth/logout` с тем же заголовком. `X-Account-Id` больше не работает.
Фронт шлёт только `clothes_id` и `count`, сумму считает бэк (`app/pricing.py`).

## Статусы
Ошибки: `{"status": 404, "message": "..."}`, тексты в `app/errors.py`.

## Тесты
```bash
pip install -r requirements-dev.txt
pytest                                                   # SQLite
TEST_DATABASE_URL=postgresql+psycopg2://.../shop_test pytest   # PostgreSQL (ОТДЕЛЬНАЯ база, таблицы стираются)
```

## Перед выходом в интернет
HTTPS через reverse proxy (`uvicorn --proxy-headers --forwarded-allow-ips=<ip прокси>`, без `--reload`),
лимит запросов на прокси, отдельный пользователь БД без прав суперпользователя, бэкапы.
