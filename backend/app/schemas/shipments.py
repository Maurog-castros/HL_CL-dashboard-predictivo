"""Schemas for normalized shipment dashboard queries."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ShipmentListFilters(BaseModel):
    """Supported dashboard query filters."""

    search: str | None = Field(default=None, max_length=80)
    carrier_name: str | None = Field(default=None, max_length=120)
    status_code: str | None = Field(default=None, max_length=80)
    client_id: int | None = None
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)


class ShipmentContainerItem(BaseModel):
    """Flattened shipment/container row for dashboards."""

    model_config = ConfigDict(from_attributes=True)

    legacy_bl_id: int
    legacy_container_id: int
    legacy_client_id: int
    bl_number: str
    container_number: str
    client_name: str
    scheduled_eta: date | None
    actual_eta: date | None
    delivered_document_at: date | None
    port_name: str | None
    vessel_name: str | None
    carrier_name: str | None
    agency_name: str | None
    status_code: str | None
    status_name: str | None
    inspection_required: bool
    guarantee_required: bool
    duty_paid: bool
    remittance_paid: bool
    transport_paid: bool
    payment_closed: bool
    remittance_amount: Decimal | None
    transport_amount: Decimal | None
    container_document_count: int
    client_document_count: int
    missing_upload_document_count: int
    updated_at: datetime


class ShipmentListResponse(BaseModel):
    """Paginated dashboard response."""

    total: int
    limit: int
    offset: int
    items: list[ShipmentContainerItem]


class MetricBucket(BaseModel):
    """Named aggregate bucket."""

    key: str
    label: str
    count: int


class TopClientMetric(BaseModel):
    """Client volume aggregate."""

    legacy_client_id: int
    client_name: str
    container_count: int
    bl_count: int


class ShipmentMetricsResponse(BaseModel):
    """Operational KPIs for dashboard cards and charts."""

    total_containers: int
    total_bls: int
    total_clients: int
    containers_with_missing_uploads: int
    containers_without_actual_eta: int
    containers_without_delivered_document: int
    containers_pending_payment: int
    containers_in_open_status: int
    by_status: list[MetricBucket]
    by_carrier: list[MetricBucket]
    top_clients: list[TopClientMetric]


class MissingDocumentItem(BaseModel):
    """Document reference missing from the public uploads index."""

    legacy_bl_id: int
    legacy_container_id: int
    legacy_client_id: int
    bl_number: str
    container_number: str
    client_name: str
    carrier_name: str | None
    scheduled_eta: date | None
    status_code: str | None
    status_name: str | None
    content_type: str
    document_type: str | None
    original_name: str | None
    storage_name: str
    public_url: str
    priority: str


class MissingDocumentResponse(BaseModel):
    """Paginated missing document response."""

    total: int
    limit: int
    offset: int
    items: list[MissingDocumentItem]
