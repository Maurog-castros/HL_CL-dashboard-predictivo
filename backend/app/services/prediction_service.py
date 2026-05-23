"""Domain service for shipment risk scoring."""

from datetime import UTC, datetime

import structlog

from backend.app.schemas.predictions import ShipmentRiskRequest, ShipmentRiskResponse

logger = structlog.get_logger(__name__)


class ShipmentPredictionService:
    """Deterministic baseline until ML model serving is introduced."""

    HIGH_RISK_HOURS_TO_STACKING = 24
    MEDIUM_RISK_HOURS_TO_STACKING = 72

    def score_risk(self, request: ShipmentRiskRequest) -> ShipmentRiskResponse:
        """Score shipment risk while tolerating null ETA/ETD values."""
        now = datetime.now(UTC)

        if request.stacking_deadline is None:
            logger.info("risk_scored_without_stacking_deadline", bl_number=request.bl_number)
            return ShipmentRiskResponse(
                bl_number=request.bl_number,
                risk_level="unknown",
                score=0.0,
                reason="stacking_deadline_missing",
            )

        deadline = self._as_utc(request.stacking_deadline)
        hours_to_deadline = (deadline - now).total_seconds() / 3600

        if hours_to_deadline < self.HIGH_RISK_HOURS_TO_STACKING:
            return ShipmentRiskResponse(
                bl_number=request.bl_number,
                risk_level="high",
                score=0.9,
                reason="stacking_deadline_under_24h",
            )

        if hours_to_deadline < self.MEDIUM_RISK_HOURS_TO_STACKING:
            return ShipmentRiskResponse(
                bl_number=request.bl_number,
                risk_level="medium",
                score=0.6,
                reason="stacking_deadline_under_72h",
            )

        return ShipmentRiskResponse(
            bl_number=request.bl_number,
            risk_level="low",
            score=0.2,
            reason="stacking_deadline_available",
        )

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
