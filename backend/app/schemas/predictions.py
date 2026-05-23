"""Schemas for predictive ETA and operational risk endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

RiskLevel = Literal["low", "medium", "high", "unknown"]


class ShipmentRiskRequest(BaseModel):
    """Input for operational shipment risk scoring."""

    bl_number: str = Field(min_length=3, max_length=64)
    origin_port: str = Field(min_length=3, max_length=10)
    destination_port: str = Field(min_length=3, max_length=10)
    etd: datetime | None = None
    eta: datetime | None = None
    stacking_deadline: datetime | None = None


class ShipmentRiskResponse(BaseModel):
    """Risk output with degradation-friendly explanation."""

    bl_number: str
    risk_level: RiskLevel
    score: float = Field(ge=0.0, le=1.0)
    reason: str
