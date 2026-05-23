"""Dashboard shipment endpoints backed by normalized PostgreSQL data."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db_session
from backend.app.repositories.shipment_repository import ShipmentRepository
from backend.app.schemas.shipments import (
    MissingDocumentResponse,
    ShipmentListFilters,
    ShipmentListResponse,
    ShipmentMetricsResponse,
)
from backend.app.services.shipment_service import ShipmentService

router = APIRouter()


def get_shipment_service(
    session: AsyncSession = Depends(get_db_session),
) -> ShipmentService:
    return ShipmentService(ShipmentRepository(session))


@router.get("", response_model=ShipmentListResponse, summary="Listar embarques normalizados")
async def list_shipments(
    service: Annotated[ShipmentService, Depends(get_shipment_service)],
    search: Annotated[str | None, Query(max_length=80)] = None,
    carrier_name: Annotated[str | None, Query(max_length=120)] = None,
    status_code: Annotated[str | None, Query(max_length=80)] = None,
    client_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ShipmentListResponse:
    filters = ShipmentListFilters(
        search=search,
        carrier_name=carrier_name,
        status_code=status_code,
        client_id=client_id,
        limit=limit,
        offset=offset,
    )
    return await service.list_shipments(filters)


@router.get(
    "/metrics",
    response_model=ShipmentMetricsResponse,
    summary="KPIs operacionales de embarques",
)
async def get_shipment_metrics(
    service: Annotated[ShipmentService, Depends(get_shipment_service)],
    search: Annotated[str | None, Query(max_length=80)] = None,
    carrier_name: Annotated[str | None, Query(max_length=120)] = None,
    status_code: Annotated[str | None, Query(max_length=80)] = None,
    client_id: int | None = None,
) -> ShipmentMetricsResponse:
    filters = ShipmentListFilters(
        search=search,
        carrier_name=carrier_name,
        status_code=status_code,
        client_id=client_id,
        limit=1,
        offset=0,
    )
    return await service.get_metrics(filters)


@router.get("/export.csv", response_class=Response, summary="Exportar vista filtrada a CSV")
async def export_shipments_csv(
    service: Annotated[ShipmentService, Depends(get_shipment_service)],
    search: Annotated[str | None, Query(max_length=80)] = None,
    carrier_name: Annotated[str | None, Query(max_length=120)] = None,
    status_code: Annotated[str | None, Query(max_length=80)] = None,
    client_id: int | None = None,
) -> Response:
    filters = ShipmentListFilters(
        search=search,
        carrier_name=carrier_name,
        status_code=status_code,
        client_id=client_id,
        limit=500,
        offset=0,
    )
    content = await service.export_shipments_csv(filters)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=shipments_export.csv"},
    )


@router.get(
    "/missing-documents",
    response_model=MissingDocumentResponse,
    summary="Listar documentos faltantes en uploads",
)
async def list_missing_documents(
    service: Annotated[ShipmentService, Depends(get_shipment_service)],
    search: Annotated[str | None, Query(max_length=80)] = None,
    carrier_name: Annotated[str | None, Query(max_length=120)] = None,
    status_code: Annotated[str | None, Query(max_length=80)] = None,
    client_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MissingDocumentResponse:
    filters = ShipmentListFilters(
        search=search,
        carrier_name=carrier_name,
        status_code=status_code,
        client_id=client_id,
        limit=limit,
        offset=offset,
    )
    return await service.list_missing_documents(filters)
