"""
H-L Predictive Intelligence — Router Principal API v1

Agrega todos los endpoints bajo el prefijo /api/v1/
"""

from fastapi import APIRouter

from backend.app.api.v1.endpoints import documents, health, predictions, shipments

api_router = APIRouter()

# ─── Endpoints del sistema ───────────────────────────────────
api_router.include_router(
    health.router,
    prefix="/health",
    tags=["System"],
)

# ─── Endpoints de documentos BL ──────────────────────────────
api_router.include_router(
    documents.router,
    prefix="/documents",
    tags=["Documents"],
)

# ─── Endpoints de predicciones ───────────────────────────────
api_router.include_router(
    predictions.router,
    prefix="/predictions",
    tags=["Predictions"],
)

# ─── Endpoints de dashboard operacional ─────────────────────
api_router.include_router(
    shipments.router,
    prefix="/shipments",
    tags=["Shipments"],
)
