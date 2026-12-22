# Architecture

ZOMIRA is a **modular monolith**: one FastAPI backend split into business modules, one React single-page application, one PostgreSQL database. Microservices are deliberately not used (see [masterprompt.md](masterprompt.md) §14).

## Components

```
Browser ──► Frontend (Vite dev server / Nginx in production)
              │  same-origin /api
              ▼
           Backend (FastAPI, uvicorn)
              │
              ├── PostgreSQL 17  (SQLAlchemy 2.0 async, psycopg 3)
              └── Redis 7        (Pub/Sub for real-time events; REALTIME_BACKEND=redis)

Worker process (python -m app.worker) runs background jobs: closing unpaid orders, moving stale delivery offers, and sending emails.
```

The frontend calls `/api` on its own origin. In development, Vite proxies `/api` to the backend. In production, Nginx will do the same. This keeps cookies same-origin, which suits the HttpOnly cookie session planned for Phase 02.

## Backend layout (Phase 01)

```
backend/app/
├── main.py            # create_app(): middleware, exception handlers, routers, lifespan
├── core/
│   ├── config.py      # Settings (pydantic-settings), env-driven, no secret defaults
│   ├── database.py    # async engine, session dependency, naming convention, Base
│   ├── exceptions.py  # AppError hierarchy and the global error envelope
│   └── logging.py     # root logging setup
└── api/
    ├── router.py      # aggregates module routers under /api
    └── health.py      # liveness and readiness probes
```

Business modules (`modules/auth`, `modules/restaurants`, …) are added in their phases using the structure in the master prompt: `models.py`, `schemas.py`, `router.py`, `service.py`, `repository.py`.

## Frontend layout (Phase 01)

```
frontend/src/
├── app/               # router, providers (error boundary, React Query), root layout
├── components/        # common (Logo), feedback (ErrorBoundary)
├── config/env.ts      # typed VITE_* access
├── features/home/     # landing page and its query hook
├── services/          # apiClient (Axios), feature API functions
├── styles/index.css   # Tailwind v4 with ZOMIRA design tokens
└── types/             # API contract types
```

Route-level code splitting uses `React.lazy`. Server state is cached by TanStack Query.

## Cross-cutting decisions

- **Configuration**: all settings come from environment variables. Missing required settings fail at startup.
- **Errors**: one JSON envelope for every error. Unexpected exceptions are logged server-side and never expose stack traces.
- **Database**: async SQLAlchemy with `pool_pre_ping`. Engine disposed on shutdown. Migrations via Alembic only.
- **Health**: `/api/health` is liveness (no dependencies). `/api/health/ready` checks PostgreSQL and returns 503 when degraded.
- **Docs**: `/api/docs` and `/api/openapi.json` are disabled when `APP_ENV=production`.
