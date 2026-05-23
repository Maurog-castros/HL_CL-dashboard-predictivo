"""Application service for shipment dashboard queries."""

import csv
from io import StringIO
from typing import Any

from backend.app.repositories.shipment_repository import ShipmentRepository
from backend.app.schemas.shipments import (
    MetricBucket,
    MissingDocumentItem,
    MissingDocumentResponse,
    ShipmentContainerItem,
    ShipmentListFilters,
    ShipmentListResponse,
    ShipmentMetricsResponse,
    TopClientMetric,
)


class ShipmentService:
    """Coordinates shipment list reads and response shaping."""

    def __init__(self, repository: ShipmentRepository) -> None:
        self._repository = repository

    async def list_shipments(self, filters: ShipmentListFilters) -> ShipmentListResponse:
        total = await self._repository.count(filters)
        rows = await self._repository.list(filters)

        return ShipmentListResponse(
            total=total,
            limit=filters.limit,
            offset=filters.offset,
            items=[ShipmentContainerItem.model_validate(row) for row in rows],
        )

    async def get_metrics(self, filters: ShipmentListFilters) -> ShipmentMetricsResponse:
        metrics = await self._repository.metrics(filters)
        summary = metrics["summary"]

        return ShipmentMetricsResponse(
            total_containers=summary["total_containers"],
            total_bls=summary["total_bls"],
            total_clients=summary["total_clients"],
            containers_with_missing_uploads=summary["containers_with_missing_uploads"],
            containers_without_actual_eta=summary["containers_without_actual_eta"],
            containers_without_delivered_document=summary[
                "containers_without_delivered_document"
            ],
            containers_pending_payment=summary["containers_pending_payment"],
            containers_in_open_status=summary["containers_in_open_status"],
            by_status=[MetricBucket.model_validate(row) for row in metrics["by_status"]],
            by_carrier=[MetricBucket.model_validate(row) for row in metrics["by_carrier"]],
            top_clients=[
                TopClientMetric.model_validate(row) for row in metrics["top_clients"]
            ],
        )

    async def export_shipments_csv(self, filters: ShipmentListFilters) -> str:
        rows = await self._repository.list_for_export(filters)
        return self._to_csv(rows)

    async def list_missing_documents(
        self, filters: ShipmentListFilters
    ) -> MissingDocumentResponse:
        total = await self._repository.count_missing_documents(filters)
        rows = await self._repository.list_missing_documents(filters)

        return MissingDocumentResponse(
            total=total,
            limit=filters.limit,
            offset=filters.offset,
            items=[MissingDocumentItem.model_validate(row) for row in rows],
        )

    def _to_csv(self, rows: list[dict[str, Any]]) -> str:
        if not rows:
            return ""

        output = StringIO()
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        return output.getvalue()
