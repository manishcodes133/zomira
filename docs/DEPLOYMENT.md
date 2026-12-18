# Deployment

**Status: local Docker Compose only. Production deployment (Nginx, AWS EC2, CI/CD) is planned for Phase 12.**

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

## Production (planned)

Phase 12 will add the production Dockerfiles (multi-stage, non-root), an Nginx reverse proxy serving the built frontend and proxying `/api` and WebSockets, health checks, CI/CD with GitHub Actions, and AWS EC2 deployment. This page will be updated at that point.
