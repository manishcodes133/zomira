import logging
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger(__name__)


class LivenessResponse(BaseModel):
    status: Literal["ok"]


class ReadinessChecks(BaseModel):
    database: Literal["ok", "error"]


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

    overall: Literal["ok", "degraded"] = "ok" if database_status == "ok" else "degraded"
    payload = ReadinessResponse(status=overall, checks=ReadinessChecks(database=database_status))
    return JSONResponse(
        status_code=200 if overall == "ok" else 503,
        content=payload.model_dump(),
    )
