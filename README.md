# FastAPI E-Commerce Platform

An advanced FastAPI starter for e-commerce backends with:

- JWT authentication with access and refresh tokens
- Customer and admin roles
- Category and product catalog management
- Cart lifecycle with stock validation
- Coupon-aware checkout and order creation
- Admin order management and analytics
- Async SQLAlchemy 2.0 setup
- Seed script and end-to-end API tests

## Project structure

```text
app/
  api/
  core/
  db/
  models/
  schemas/
  services/
  utils/
tests/
```

## Quick start

1. Create a virtual environment and install dependencies.
   On this machine, `Python 3.15.0a7` was too new for a few ecosystem packages, so `Python 3.12` was used:

```bash
py -3.12 -m venv .venv312
.venv312\Scripts\activate
pip install -e .[dev]
```

2. Copy the environment file:

```bash
copy .env.example .env
```

3. Run the app:

```bash
uvicorn app.main:app --reload
```

4. Open the API docs:

`http://127.0.0.1:8000/docs`

## Demo accounts

If `INITIAL_ADMIN_EMAIL` and `INITIAL_ADMIN_PASSWORD` are set, the app creates an admin user on startup.

You can also seed demo data:

```bash
python -m app.utils.seed
```

Seeded credentials:

- Admin: `admin@example.com` / `admin123`
- Customer: `customer@example.com` / `customer123`

## Main API areas

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/catalog/products`
- `POST /api/v1/cart/items`
- `POST /api/v1/orders/checkout`
- `GET /api/v1/admin/dashboard`

## Notes

- The default database is SQLite for fast local setup.
- For production, pair this with Alembic migrations, a production database, and a real payment provider.
