# Hotel Reservation System

Guests search, book and pay for rooms. Managers run rooms and pricing.
Administrators see reservations, payments and occupancy.

- **Frontend:** Vue 3 (Composition API), Vite, Vue Router, Pinia, TanStack Query, Vitest (`frontend/`)
- **API:** Python 3.12+, Django 5.2 LTS, Django REST Framework, drf-spectacular, pytest-django (`backend/`)
- **Database:** PostgreSQL (Docker locally, Amazon RDS in production)

Planning: [backlog](docs/backlog.md) · [data model sketch](docs/erd.md)

Live URL: _not deployed yet_

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Node.js 22.18+ or 24.12+
- Docker (for the local Postgres)

## Local setup

```bash
# 1. Database (Postgres 17 on localhost:5433)
docker compose up -d

# 2. API on http://localhost:8000
cd backend
cp .env.example .env          # local-only values; .env is git-ignored
uv sync
uv run python manage.py migrate
uv run python manage.py runserver

# 3. Frontend on http://localhost:5173 (in another terminal)
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and search for a stay; room types for your dates mean the
API is up. http://localhost:5173/api/health/ should answer `{"status": "ok"}`. The
Vite dev server proxies `/api` to Django, so the browser sees one origin.

- API docs (Swagger UI): http://localhost:8000/api/docs/
- OpenAPI schema: http://localhost:8000/api/schema/
- Django admin: http://localhost:8000/admin/ (`uv run python manage.py createsuperuser` first)

### Sample data

```powershell
cd backend
uv run python manage.py seed_demo_data --password <pick a password>
```

This loads 8 room types, 29 rooms, 10 guests (`guest01@willow.example` to
`guest10@willow.example`), a manager (`manager@willow.example`), an admin
(`admin@willow.example`) and 34 reservations: past, under way, upcoming, cancelled,
on hold and modified. They all sign in with the password you give, which can also come
from a `DEMO_PASSWORD` environment variable. Reservation dates count from today.
Running it again changes nothing; add `--reset` to redate the reservations from
today. Details are in `backend/apps/core/demo_data.py`.

## Tests and linting

```bash
cd backend
uv run pytest
uv run ruff check . && uv run ruff format --check .

cd frontend
npm run test:unit -- --run
npm run lint
npm run format
```

GitHub Actions runs the same checks on every pull request. To also run the linting and
formatting on each commit, turn on the pre-commit hooks once, from the repo root:

```bash
uv tool install pre-commit
uvx pre-commit install
```

If a hook reformats a file, the commit stops. Add the file again and commit.

## Project layout

```
backend/
  config/          Django settings, root URLs, WSGI/ASGI
  apps/core/       Shared pieces (health check); add new apps under apps/
frontend/
  src/api/         fetch wrapper (cookies + CSRF, ApiError)
  src/router/      routes and (later) role guards
  src/stores/      Pinia stores
  src/views/       page components
docs/              backlog, ERD, design decisions
```

New Django apps go in `backend/apps/<name>/` and are registered as `apps.<name>` in
`INSTALLED_APPS`. Business rules belong in a `services.py` or on model methods, not in views.

## Environment variables

| Variable | Where | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | backend | Django secret key |
| `DJANGO_DEBUG` | backend | `True` locally only |
| `DJANGO_ALLOWED_HOSTS` | backend | Comma-separated host names |
| `DATABASE_URL` | backend | `postgres://user:pass@host:port/db` |
| `CORS_ALLOWED_ORIGINS` | backend | Frontend origins (CloudFront URL in production) |
| `CSRF_TRUSTED_ORIGINS` | backend | Same as above |
| `STRIPE_SECRET_KEY` | backend | Stripe test-mode secret key |
| `STRIPE_WEBHOOK_SECRET` | backend | Stripe webhook signing secret; `stripe listen` prints one locally |
| `VITE_API_BASE_URL` | frontend | API URL in production; empty in development |

Never commit real values. In AWS they come from Secrets Manager or SSM Parameter Store.
