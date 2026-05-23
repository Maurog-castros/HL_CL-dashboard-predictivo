from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi.testclient import TestClient

from backend.app.api.v1.endpoints.shipments import get_shipment_service
from backend.app.main import create_application
from backend.app.schemas.shipments import (
    MetricBucket,
    MissingDocumentItem,
    MissingDocumentResponse,
    ShipmentContainerItem,
    ShipmentListResponse,
    ShipmentMetricsResponse,
    TopClientMetric,
)


class FakeShipmentService:
    async def list_shipments(self, filters):
        return ShipmentListResponse(
            total=1,
            limit=filters.limit,
            offset=filters.offset,
            items=[
                ShipmentContainerItem(
                    legacy_bl_id=2162,
                    legacy_container_id=2321,
                    legacy_client_id=171,
                    bl_number="COSU6452102290",
                    container_number="FCIU9824367",
                    client_name="SOCIEDAD COMERCIAL HUIYUAN SPA",
                    scheduled_eta=date(2026, 6, 5),
                    actual_eta=None,
                    delivered_document_at=None,
                    port_name="PUERTO COLUMBO S.A. (SAN ANTONIO)",
                    vessel_name="BUQUE NO INFORMADO",
                    carrier_name="COSCO",
                    agency_name="H-L",
                    status_code="EN_MAR",
                    status_name="EN MAR",
                    inspection_required=False,
                    guarantee_required=False,
                    duty_paid=False,
                    remittance_paid=False,
                    transport_paid=False,
                    payment_closed=False,
                    remittance_amount=None,
                    transport_amount=Decimal("100000.00"),
                    container_document_count=2,
                    client_document_count=1,
                    missing_upload_document_count=1,
                    updated_at=datetime(2026, 5, 23, 12, 0, tzinfo=UTC),
                )
            ],
        )

    async def export_shipments_csv(self, filters):
        return "bl_number,container_number\nCOSU6452102290,FCIU9824367\n"

    async def list_missing_documents(self, filters):
        return MissingDocumentResponse(
            total=1,
            limit=filters.limit,
            offset=filters.offset,
            items=[
                MissingDocumentItem(
                    legacy_bl_id=2162,
                    legacy_container_id=2321,
                    legacy_client_id=171,
                    bl_number="COSU6452102290",
                    container_number="FCIU9824367",
                    client_name="SOCIEDAD COMERCIAL HUIYUAN SPA",
                    carrier_name="COSCO",
                    scheduled_eta=date(2026, 7, 4),
                    status_code="EN_MAR",
                    status_name="EN MAR",
                    content_type="contenedor",
                    document_type="OTRO",
                    original_name="packing-list.pdf",
                    storage_name="missing.pdf",
                    public_url="https://h-l.cl/uploads/missing.pdf",
                    priority="alta",
                )
            ],
        )

    async def get_metrics(self, filters):
        return ShipmentMetricsResponse(
            total_containers=10,
            total_bls=8,
            total_clients=3,
            containers_with_missing_uploads=2,
            containers_without_actual_eta=1,
            containers_without_delivered_document=4,
            containers_pending_payment=5,
            containers_in_open_status=6,
            by_status=[MetricBucket(key="EN_MAR", label="EN MAR", count=6)],
            by_carrier=[MetricBucket(key="COSCO", label="COSCO", count=7)],
            top_clients=[
                TopClientMetric(
                    legacy_client_id=171,
                    client_name="SOCIEDAD COMERCIAL HUIYUAN SPA",
                    container_count=4,
                    bl_count=3,
                )
            ],
        )


def test_list_shipments_returns_paginated_response() -> None:
    app = create_application()
    app.dependency_overrides[get_shipment_service] = lambda: FakeShipmentService()
    client = TestClient(app)

    response = client.get("/api/v1/shipments?limit=10&offset=0&carrier_name=COSCO")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["limit"] == 10
    assert payload["items"][0]["bl_number"] == "COSU6452102290"
    assert payload["items"][0]["container_document_count"] == 2
    assert payload["items"][0]["missing_upload_document_count"] == 1


def test_shipment_metrics_returns_dashboard_kpis() -> None:
    app = create_application()
    app.dependency_overrides[get_shipment_service] = lambda: FakeShipmentService()
    client = TestClient(app)

    response = client.get("/api/v1/shipments/metrics?carrier_name=COSCO")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_containers"] == 10
    assert payload["containers_pending_payment"] == 5
    assert payload["by_status"][0]["key"] == "EN_MAR"
    assert payload["by_carrier"][0]["count"] == 7
    assert payload["top_clients"][0]["legacy_client_id"] == 171


def test_export_shipments_csv_returns_attachment() -> None:
    app = create_application()
    app.dependency_overrides[get_shipment_service] = lambda: FakeShipmentService()
    client = TestClient(app)

    response = client.get("/api/v1/shipments/export.csv?carrier_name=COSCO")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert "COSU6452102290,FCIU9824367" in response.text


def test_missing_documents_returns_priority_queue() -> None:
    app = create_application()
    app.dependency_overrides[get_shipment_service] = lambda: FakeShipmentService()
    client = TestClient(app)

    response = client.get("/api/v1/shipments/missing-documents?limit=10")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["priority"] == "alta"
    assert payload["items"][0]["storage_name"] == "missing.pdf"
