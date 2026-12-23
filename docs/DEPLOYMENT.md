# Deployment

**Status: production images, Nginx, production Compose and CI are in place (Phase 12). The AWS account, domain and TLS setup are done by the operator; see [Production](#production).**

## Environments

| Environment | `APP_ENV` | Configuration source | Notes |
| --- | --- | --- | --- |
| Local | `local` | `.env` (from `.env.example`) | Placeholder credentials. Not committed. |
| Staging | `staging` | Platform or CI secret store | Real non-production credentials. Razorpay test keys. |
| Production | `production` | Platform or CI secret store | API docs disabled. Strong, unique secrets. |

Rules:

- Never commit real `.env` files or credentials.
- Never reuse placeholder values from `.env.example` outside local development.
- Secrets live in environment variables, never in source or images.

## Local stack

See [DEVELOPMENT.md](DEVELOPMENT.md) and the [README](../README.md#quick-start-docker).

## Production

### What is in the repository

| File | Purpose |
| --- | --- |
| `backend/Dockerfile` | Two-stage image: wheels are built once, then installed into a slim runtime. Runs as `appuser` (uid 10001). Serves uvicorn with `--proxy-headers`. |
| `frontend/Dockerfile.production` | Builds the frontend with Node, then serves it with `nginxinc/nginx-unprivileged` on port 8080 (non-root). |
| `frontend/nginx.conf` | Serves the single-page app, proxies `/api/` (REST and `/api/ws` WebSockets), sets security headers and a Content-Security-Policy that allows Razorpay checkout. |
| `docker-compose.prod.yml` | Single-host stack: PostgreSQL, Redis, a one-shot `migrate` job, `backend`, `worker` and `frontend`. Only the frontend port is published. |
| `.env.production.example` | Template for the server's `.env.production`. Placeholders only. |
| `.github/workflows/ci.yml` | On push to `main` and on pull requests: backend tests against PostgreSQL, frontend lint and build, production image builds. |
| `.dockerignore` (backend, frontend) | Keeps `.env`, `media/`, caches and `node_modules` out of the images. |

### What the application enforces in production

With `APP_ENV=production` the API refuses to start unless these hold (`backend/app/core/config.py`):

- `AUTH_COOKIE_SECURE=true`
- `JWT_SECRET_KEY` is not a placeholder (it must not contain `change-me`)
- `CORS_ORIGINS` lists only public `https://` origins
- `REALTIME_BACKEND=redis`, so the API and the worker share events
- `EMAIL_BACKEND=smtp`
- `STORAGE_BACKEND=s3`
- `LOG_FORMAT=json`

API docs are disabled. HSTS is sent on every response. Every response has an `X-Request-ID` header; a client may send its own safe id (letters, digits, `.`, `_`, `-`, up to 128 characters), and that id is used in the logs.

Logs are one JSON object per line, with `time`, `level`, `logger`, `message`, and `request_id` when the line belongs to a request. Uvicorn's access logs use the same format.

`GET /api/health` is the liveness probe. `GET /api/health/ready` checks the database and, with Redis as the realtime backend, Redis. It returns `503` when either check fails.

### Deploy on a server

1. Install Docker with the Compose plugin on an Ubuntu host, for example an EC2 instance in `ap-south-1`. Open ports 80 and 443 only. Do not open 5432, 6379 or 8000.
2. Clone the repository and create the production settings:
   ```bash
   cp .env.production.example .env.production
   # Fill in every replace-with-... value. Generate the JWT secret with:
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   Keep `.env.production` on the server only. It is gitignored.
3. Start the stack:
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
   ```
   `migrate` runs `alembic upgrade head` and exits. `backend` and `worker` start only after it succeeds.
4. Check the stack:
   ```bash
   curl -fsS http://127.0.0.1:8080/healthz          # frontend container
   curl -fsS http://127.0.0.1:8080/api/health/ready  # database and Redis through Nginx
   ```
5. Put TLS in front of port `HTTP_PORT`. Use an AWS Application Load Balancer with an ACM certificate, or a host reverse proxy such as Caddy. Point the domain at it. Then set `CORS_ORIGINS` to that domain and restart the stack.
6. Set up the Razorpay webhook in the dashboard. Its URL is `https://<domain>/api/payments/razorpay/webhook`, and its secret goes in `RAZORPAY_WEBHOOK_SECRET`. Use live keys only after the account is approved.
7. Back up PostgreSQL. The `postgres_data` volume holds all data. Take snapshots of the EBS volume or run `pg_dump` on a schedule.

### Limits of this setup

- It is one host. There is no autoscaling and no multi-host scheduling. Scaling beyond one host needs a managed database, managed Redis and a container service, which is a separate decision.
- Images are not pushed to a registry. CI builds them to check the Dockerfiles. Each deploy builds on the server.
- Sign-in limits use the client address that Nginx records. Nginx overwrites `X-Forwarded-For` with the address it receives. Behind an AWS load balancer, every request would then appear to come from the load balancer, so all users would share one IP limit. In that case, configure Nginx's `real_ip` module to read the client address from the load balancer's header, and trust only the load balancer's subnet.
- Nothing rotates secrets automatically, and there is no alerting. Watch the health endpoints and the JSON logs with the log collector you choose.
- Phase 12's CI does not deploy. Deployment stays a manual step until a registry and a target are chosen.
