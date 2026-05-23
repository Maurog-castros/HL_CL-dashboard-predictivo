"""Operational health endpoints."""

from typing import Any

from fastapi import APIRouter
from sqlalchemy import text

from backend.app.core.config import settings
from backend.app.db.session import engine

router = APIRouter()


@router.get("", summary="Healthcheck versionado")
async def healthcheck() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.PROJECT_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@router.get("/ready", summary="Readiness con dependencias críticas")
async def readiness() -> dict[str, Any]:
    checks: dict[str, str] = {"database": "unknown"}

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "degraded"

    status = "ok" if all(value == "ok" for value in checks.values()) else "degraded"
    return {"status": status, "checks": checks}
