"""Predictive endpoints for logistics risk."""

from fastapi import APIRouter

from backend.app.schemas.predictions import ShipmentRiskRequest, ShipmentRiskResponse
from backend.app.services.prediction_service import ShipmentPredictionService

router = APIRouter()
prediction_service = ShipmentPredictionService()


@router.post(
    "/shipment-risk",
    response_model=ShipmentRiskResponse,
    summary="Estimar riesgo operacional de embarque",
)
async def score_shipment_risk(request: ShipmentRiskRequest) -> ShipmentRiskResponse:
    return prediction_service.score_risk(request)
