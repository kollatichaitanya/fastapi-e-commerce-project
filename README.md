# FastAPI E-Commerce Platform with AI Chatbot

An advanced FastAPI starter for e-commerce backends with:

- JWT authentication with access and refresh tokens
- Customer and admin roles
- Category and product catalog management
- Cart lifecycle with stock validation
- Coupon-aware checkout and order creation
- Admin order management and analytics
- AI chatbot shopping assistant for catalog search and cart summaries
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
- `POST /api/v1/chatbot/message`
- `POST /api/v1/cart/items`
- `POST /api/v1/orders/checkout`
- `GET /api/v1/admin/dashboard`

## AI chatbot assistant

The app now includes a shopping assistant at `POST /api/v1/chatbot/message`.

Example request:

```json
{
  "message": "Recommend audio products under 100",
  "max_results": 3,
  "conversation": [
    {
      "role": "user",
      "content": "I need something for my desk setup."
    }
  ]
}
```

If you include a bearer token, the assistant can also summarize the signed-in user's cart:

```json
{
  "message": "What is in my cart?"
}
```

The assistant is grounded in your catalog and cart data.

- Without `OPENAI_API_KEY`, it uses a built-in fallback engine so the feature works immediately.
- With `OPENAI_API_KEY`, it upgrades the reply generation through the OpenAI Responses API while still using store data from your database as the source of truth.

## Notes

- The default database is SQLite for fast local setup.
- For production, pair this with Alembic migrations, a production database, and a real payment provider.

## Deployment

This repo is now Docker-ready for cloud deployment.

### Recommended production setup

- Use a managed PostgreSQL database, not SQLite.
- Set `DATABASE_URL` from your host's database service. The app accepts hosted `postgres://...` and `postgresql://...` URLs and normalizes them for async SQLAlchemy.
- Set a strong `JWT_SECRET_KEY`.
- Set `ENVIRONMENT=production`.
- Set `CORS_ORIGINS` to your frontend domain instead of `*`.

### Required environment variables

- `DATABASE_URL`
- `JWT_SECRET_KEY`
- `ENVIRONMENT=production`
- `INITIAL_ADMIN_EMAIL`
- `INITIAL_ADMIN_PASSWORD`

### Optional AI environment variables

- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `OPENAI_BASE_URL`
- `OPENAI_TIMEOUT_SECONDS`

### Docker

Build locally:

```bash
docker build -t fastapi-ecommerce-platform .
```

Run locally with Docker:

```bash
docker run -p 8000:8000 ^
  -e DATABASE_URL=sqlite+aiosqlite:///./ecommerce.db ^
  -e JWT_SECRET_KEY=change-me ^
  -e ENVIRONMENT=production ^
  fastapi-ecommerce-platform
```

### Railway

Railway's current docs say it will build and deploy using a root-level `Dockerfile` when one is present.

Typical flow:

1. Create a new Railway project from your GitHub repo.
2. Add a PostgreSQL service.
3. Add the web service from this repo.
4. Set `DATABASE_URL`, `JWT_SECRET_KEY`, `ENVIRONMENT`, `INITIAL_ADMIN_EMAIL`, and `INITIAL_ADMIN_PASSWORD`.
5. Deploy and verify `/health`.

### Render

Render's FastAPI docs show a Python-runtime setup, but this repo is also ready to deploy as a Docker web service from GitHub.

Typical flow:

1. Create a PostgreSQL database.
2. Create a new Web Service from this repo.
3. Choose the Docker runtime.
4. Set the same production environment variables.
5. Set the health check path to `/health`.
