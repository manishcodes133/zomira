# ZOMIRA

**Cravings Deserve Better.** A multi-restaurant food ordering and delivery platform for India.

Status: **Phase 11 (Super admin) complete.** Super admins see a platform dashboard, approve or suspend restaurants and delivery partners, search and suspend or reactivate users, manage coupons and commission rates, monitor orders, payments and refunds, and read an audit log of every administrative change. Status: **Phase 11 (Super admin) complete.** Sign-up, sign-in, sessions with rotating refresh tokens, and roles work. Restaurants can register, submit for review, and be approved by an admin. Owners manage hours, categories, cuisines, staff, and the full menu with photos, variants, add-ons and stock. Customers can browse, search and filter approved restaurants, save favourites, keep a cart from one restaurant, manage addresses, apply coupons, place orders (cash on delivery or online through Razorpay), follow order status, and cancel before the restaurant accepts. Restaurants can accept, reject and advance orders through the API. Restaurants have a live order queue (accept, reject, prepare, delay) and a sales dashboard. Customers, restaurants and delivery partners receive live updates over an authenticated WebSocket, with a stored notification list and email for important messages. A background worker closes unpaid orders and moves stale delivery offers. Delivery partners can apply, be approved by an admin, go online, receive offers (nearest first, with timeouts), pick up, deliver, and collect cash on delivery. Distances use a straight-line fallback until a road-distance provider is configured. See [docs/PRD.md](docs/PRD.md) for the roadmap.

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite 8, React Router 8, Tailwind CSS 4, TanStack Query, Axios |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic, psycopg 3 |
| Data | PostgreSQL 17, Redis 7 |
| Dev infrastructure | Docker, Docker Compose |

Supported runtimes: **Node.js 22.12+**, **Python 3.12+**, **Docker Compose v2**.

## Quick start (Docker)

```bash
cp .env.example .env            # PowerShell: Copy-Item .env.example .env
docker compose up --build -d
docker compose exec backend alembic upgrade head
```

The `.env` file must define `JWT_SECRET_KEY` (see `.env.example`). Then open http://localhost:5173, create an account and sign in.

| Service | URL |
| --- | --- |
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000/api (host port set by `BACKEND_PORT`) |
| API docs (non-production) | http://localhost:8000/api/docs |
| Readiness | http://localhost:8000/api/health/ready |

If a port is already used on your machine, change `POSTGRES_PORT`, `REDIS_PORT` or `BACKEND_PORT` in `.env`.

## Quick start (without Docker)

Requires local PostgreSQL and Redis (Redis is only needed from Phase 10).

```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate              # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
set DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/zomira   # PowerShell: $env:DATABASE_URL = "..."
alembic upgrade head
uvicorn app.main:app --reload
pytest

# Frontend (separate terminal)
cd frontend
npm ci
npm run dev        # proxies /api to http://localhost:8000
npm run build      # typecheck + production build
npm run lint
```

## Repository layout

```
backend/     FastAPI modular monolith, Alembic migrations, tests
frontend/    React + Vite single-page application
docs/        Product, architecture, API and operations documentation
docker-compose.yml
.env.example Environment template (copy to .env; never commit .env)
```

## Documentation

- [Development guide](docs/DEVELOPMENT.md): setup, commands, conventions
- [Architecture](docs/ARCHITECTURE.md)
- [API](docs/API.md): endpoints and the error envelope
- [Database](docs/DATABASE.md)
- [Product requirements](docs/PRD.md)
- [Master prompt](docs/masterprompt.md): the full build specification and phase plan

## Security

- Secrets come only from environment variables. Do not commit `.env` files or credentials.
- Placeholder passwords in `.env.example` are for local development only.
