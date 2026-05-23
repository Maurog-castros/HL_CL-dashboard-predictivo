"""
H-L Predictive Intelligence — FastAPI Application Entry Point

Inicializa la aplicación con:
- Middleware de logging estructurado
- CORS configurado
- Lifespan (startup/shutdown) para conexiones
- Router versionado v1
- Manejo global de errores
"""

from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.v1.router import api_router
from backend.app.core.config import settings
from backend.app.core.logging import setup_logging
from backend.app.db.session import engine

# Inicializar logging estructurado antes de cualquier otra cosa
setup_logging()
logger = structlog.get_logger(__name__)


# =============================================================================
# LIFESPAN — Startup y Shutdown
# =============================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gestiona el ciclo de vida de la aplicación.
    Startup: inicializa conexiones, valida configuración.
    Shutdown: cierra conexiones limpiamente.
    """
    # ─── STARTUP ────────────────────────────────────────────
    logger.info(
        "startup",
        project=settings.PROJECT_NAME,
        version=settings.PROJECT_VERSION,
        environment=settings.ENVIRONMENT,
    )

    # Verificar conexión a DB
    try:
        async with engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        logger.info("database_connected", host=settings.POSTGRES_HOST)
    except Exception as e:
        logger.error("database_connection_failed", error=str(e))
        # En producción podría ser fatal; en dev continuamos

    logger.info("application_ready", docs_url=f"http://0.0.0.0:{settings.API_PORT}/docs")

    yield  # La aplicación corre aquí

    # ─── SHUTDOWN ────────────────────────────────────────────
    logger.info("shutdown_initiated")
    await engine.dispose()
    logger.info("shutdown_complete")


# =============================================================================
# APP FACTORY
# =============================================================================
def create_application() -> FastAPI:
    """
    Factory de la aplicación FastAPI.
    Configura middleware, routers y manejadores de error.
    """
    app = FastAPI(
        title=settings.PROJECT_NAME,
        description=(
            "Plataforma de Inteligencia Predictiva para análisis operacional "
            "y comercial de importaciones/exportaciones. "
            "Procesa documentos BL (Bill of Lading) y genera insights predictivos."
        ),
        version=settings.PROJECT_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # ─── CORS ────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ─── ROUTERS ─────────────────────────────────────────────
    app.include_router(api_router, prefix="/api/v1")

    # ─── HEALTHCHECK RAÍZ ────────────────────────────────────
    @app.get("/health", tags=["System"], summary="Healthcheck del sistema")
    async def root_health() -> dict[str, Any]:
        return {"status": "ok", "service": settings.PROJECT_NAME}

    # ─── MANEJADORES DE ERROR GLOBALES ───────────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "unhandled_exception",
            path=request.url.path,
            method=request.method,
            error=str(exc),
            exc_type=type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "internal_server_error",
                "message": "Ha ocurrido un error interno. Por favor contacte al equipo técnico.",
                "path": str(request.url.path),
            },
        )

    return app


# Instancia global de la aplicación
app = create_application()
