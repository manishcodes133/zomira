import logging
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger(__name__)


class LivenessResponse(BaseModel):
    status: Literal["ok"]


class ReadinessChecks(BaseModel):
    database: Literal["ok", "error"]
    # Present only when Redis is the realtime backend, so single-process development output is unchanged.
    redis: Literal["ok", "error"] | None = None


class ReadinessResponse(BaseModel):
    status: Literal["ok", "degraded"]
    checks: ReadinessChecks


@router.get("", response_model=LivenessResponse, summary="Liveness probe")
async def liveness() -> LivenessResponse:
    """Confirms the process is up. Does not touch external dependencies."""
    return LivenessResponse(status="ok")


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse}},
    summary="Readiness probe",
)
async def readiness(session: AsyncSession = Depends(get_db_session)) -> JSONResponse:
    """Confirms the application can serve traffic, i.e. the database answers queries."""
    database_status: Literal["ok", "error"] = "ok"
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Readiness check: database is unreachable")
        database_status = "error"

    redis_status: Literal["ok", "error"] | None = None
    settings = get_settings()
    if settings.realtime_backend == "redis":
        redis_status = await _check_redis(settings.redis_url)

    healthy = database_status == "ok" and redis_status in (None, "ok")
    payload = ReadinessResponse(
        status="ok" if healthy else "degraded",
        checks=ReadinessChecks(database=database_status, redis=redis_status),
    )
    return JSONResponse(
        status_code=200 if healthy else 503,
        content=payload.model_dump(exclude_none=True),
    )


async def _check_redis(url: str) -> Literal["ok", "error"]:
    """Pings Redis with short timeouts so a hung Redis fails the probe quickly instead of stalling it."""
    import redis.asyncio as redis

    client = redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)
    try:
        await client.ping()
        return "ok"
    except Exception:
        logger.exception("Readiness check: Redis is unreachable")
        return "error"
    finally:
        await client.aclose()
