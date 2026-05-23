"""Repository for normalized shipment dashboard reads."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.schemas.shipments import ShipmentListFilters


class ShipmentRepository:
    """Read-only SQL access for shipment/container dashboard data."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def count(self, filters: ShipmentListFilters) -> int:
        result = await self._session.execute(
            text(self._count_query(filters)),
            self._params(filters),
        )
        return int(result.scalar_one())

    async def list(self, filters: ShipmentListFilters) -> list[dict[str, Any]]:
        result = await self._session.execute(
            text(self._list_query(filters)),
            self._params(filters) | {"limit": filters.limit, "offset": filters.offset},
        )
        return [dict(row._mapping) for row in result.fetchall()]

    async def list_for_export(self, filters: ShipmentListFilters) -> list[dict[str, Any]]:
        result = await self._session.execute(
            text(self._export_query(filters)),
            self._params(filters),
        )
        return [dict(row._mapping) for row in result.fetchall()]

    async def metrics(self, filters: ShipmentListFilters) -> dict[str, Any]:
        params = self._params(filters)
        summary_result = await self._session.execute(text(self._metrics_query(filters)), params)
        status_result = await self._session.execute(text(self._status_query(filters)), params)
        carrier_result = await self._session.execute(text(self._carrier_query(filters)), params)
        clients_result = await self._session.execute(text(self._top_clients_query(filters)), params)

        return {
            "summary": dict(summary_result.one()._mapping),
            "by_status": [dict(row._mapping) for row in status_result.fetchall()],
            "by_carrier": [dict(row._mapping) for row in carrier_result.fetchall()],
            "top_clients": [dict(row._mapping) for row in clients_result.fetchall()],
        }

    async def count_missing_documents(self, filters: ShipmentListFilters) -> int:
        result = await self._session.execute(
            text(self._missing_documents_count_query(filters)),
            self._params(filters),
        )
        return int(result.scalar_one())

    async def list_missing_documents(self, filters: ShipmentListFilters) -> list[dict[str, Any]]:
        result = await self._session.execute(
            text(self._missing_documents_query(filters)),
            self._params(filters) | {"limit": filters.limit, "offset": filters.offset},
        )
        return [dict(row._mapping) for row in result.fetchall()]

    def _params(self, filters: ShipmentListFilters) -> dict[str, Any]:
        return {
            "search": f"%{filters.search}%" if filters.search else None,
            "carrier_name": filters.carrier_name,
            "status_code": filters.status_code,
            "client_id": filters.client_id,
        }

    def _where_clause(self, filters: ShipmentListFilters) -> str:
        conditions: list[str] = []

        if filters.search:
            conditions.append(
                """
                (
                    s.bl_number ILIKE :search
                    OR c.container_number ILIKE :search
                    OR cl.name ILIKE :search
                )
                """
            )
        if filters.carrier_name:
            conditions.append("s.carrier_name = :carrier_name")
        if filters.status_code:
            conditions.append("c.status_code = :status_code")
        if filters.client_id is not None:
            conditions.append("cl.legacy_client_id = :client_id")

        if not conditions:
            return ""
        return "WHERE " + " AND ".join(conditions)

    def _base_query(self, filters: ShipmentListFilters) -> str:
        where_clause = self._where_clause(filters)
        return f"""
            FROM containers c
            INNER JOIN bills_of_lading b ON b.legacy_bl_id = c.legacy_bl_id
            INNER JOIN shipments s ON s.legacy_bl_id = b.legacy_bl_id
            INNER JOIN clients cl ON cl.legacy_client_id = s.legacy_client_id
            LEFT JOIN LATERAL (
                SELECT
                    COUNT(*) FILTER (WHERE content_type = 'contenedor') AS container_document_count,
                    COUNT(*) FILTER (WHERE content_type = 'client') AS client_document_count,
                    COUNT(*) FILTER (WHERE exists_in_upload_index = FALSE) AS missing_upload_document_count
                FROM document_files df
                WHERE
                    (df.content_type = 'contenedor' AND df.legacy_content_id = c.legacy_container_id)
                    OR (df.content_type = 'client' AND df.legacy_content_id = cl.legacy_client_id)
            ) docs ON TRUE
            {where_clause}
        """

    def _count_query(self, filters: ShipmentListFilters) -> str:
        return f"SELECT COUNT(*) {self._base_query(filters)}"

    def _list_query(self, filters: ShipmentListFilters) -> str:
        return f"""
            SELECT
                s.legacy_bl_id,
                c.legacy_container_id,
                cl.legacy_client_id,
                b.bl_number,
                c.container_number,
                cl.name AS client_name,
                s.scheduled_eta,
                s.actual_eta,
                s.delivered_document_at,
                s.port_name,
                s.vessel_name,
                s.carrier_name,
                s.agency_name,
                c.status_code,
                c.status_name,
                c.inspection_required,
                c.guarantee_required,
                c.duty_paid,
                c.remittance_paid,
                c.transport_paid,
                c.payment_closed,
                c.remittance_amount,
                c.transport_amount,
                COALESCE(docs.container_document_count, 0) AS container_document_count,
                COALESCE(docs.client_document_count, 0) AS client_document_count,
                COALESCE(docs.missing_upload_document_count, 0) AS missing_upload_document_count,
                GREATEST(c.updated_at, b.updated_at, s.updated_at, cl.updated_at) AS updated_at
            {self._base_query(filters)}
            ORDER BY s.scheduled_eta DESC NULLS LAST, s.legacy_bl_id DESC, c.legacy_container_id ASC
            LIMIT :limit OFFSET :offset
        """

    def _export_query(self, filters: ShipmentListFilters) -> str:
        return f"""
            SELECT
                b.bl_number,
                c.container_number,
                cl.name AS client_name,
                s.carrier_name,
                s.scheduled_eta,
                s.actual_eta,
                s.delivered_document_at,
                s.port_name,
                s.vessel_name,
                s.agency_name,
                c.status_code,
                c.status_name,
                c.inspection_required,
                c.guarantee_required,
                c.duty_paid,
                c.remittance_paid,
                c.transport_paid,
                c.payment_closed,
                c.remittance_amount,
                c.transport_amount,
                COALESCE(docs.container_document_count, 0) AS container_document_count,
                COALESCE(docs.client_document_count, 0) AS client_document_count,
                COALESCE(docs.missing_upload_document_count, 0) AS missing_upload_document_count
            {self._base_query(filters)}
            ORDER BY s.scheduled_eta DESC NULLS LAST, s.legacy_bl_id DESC, c.legacy_container_id ASC
            LIMIT 10000
        """

    def _metrics_query(self, filters: ShipmentListFilters) -> str:
        return f"""
            SELECT
                COUNT(*) AS total_containers,
                COUNT(DISTINCT s.legacy_bl_id) AS total_bls,
                COUNT(DISTINCT cl.legacy_client_id) AS total_clients,
                COUNT(*) FILTER (
                    WHERE COALESCE(docs.missing_upload_document_count, 0) > 0
                ) AS containers_with_missing_uploads,
                COUNT(*) FILTER (WHERE s.actual_eta IS NULL) AS containers_without_actual_eta,
                COUNT(*) FILTER (
                    WHERE s.delivered_document_at IS NULL
                ) AS containers_without_delivered_document,
                COUNT(*) FILTER (
                    WHERE c.payment_closed = FALSE
                ) AS containers_pending_payment,
                COUNT(*) FILTER (
                    WHERE COALESCE(c.status_code, '') NOT IN ('ARCHIVADO', 'FINALIZADO')
                ) AS containers_in_open_status
            {self._base_query(filters)}
        """

    def _status_query(self, filters: ShipmentListFilters) -> str:
        return f"""
            SELECT
                COALESCE(c.status_code, 'SIN_ESTADO') AS key,
                COALESCE(c.status_name, 'Sin estado') AS label,
                COUNT(*) AS count
            {self._base_query(filters)}
            GROUP BY COALESCE(c.status_code, 'SIN_ESTADO'), COALESCE(c.status_name, 'Sin estado')
            ORDER BY count DESC, label ASC
            LIMIT 20
        """

    def _carrier_query(self, filters: ShipmentListFilters) -> str:
        return f"""
            SELECT
                COALESCE(s.carrier_name, 'SIN_NAVIERA') AS key,
                COALESCE(s.carrier_name, 'Sin naviera') AS label,
                COUNT(*) AS count
            {self._base_query(filters)}
            GROUP BY COALESCE(s.carrier_name, 'SIN_NAVIERA'), COALESCE(s.carrier_name, 'Sin naviera')
            ORDER BY count DESC, label ASC
            LIMIT 20
        """

    def _top_clients_query(self, filters: ShipmentListFilters) -> str:
        return f"""
            SELECT
                cl.legacy_client_id,
                cl.name AS client_name,
                COUNT(*) AS container_count,
                COUNT(DISTINCT s.legacy_bl_id) AS bl_count
            {self._base_query(filters)}
            GROUP BY cl.legacy_client_id, cl.name
            ORDER BY container_count DESC, client_name ASC
            LIMIT 10
        """

    def _missing_documents_base_query(self, filters: ShipmentListFilters) -> str:
        where_clause = self._where_clause(filters)
        if where_clause:
            where_clause = f"{where_clause} AND df.exists_in_upload_index = FALSE"
        else:
            where_clause = "WHERE df.exists_in_upload_index = FALSE"

        return f"""
            FROM document_files df
            LEFT JOIN containers c
                ON df.content_type = 'contenedor'
               AND c.legacy_container_id = df.legacy_content_id
            LEFT JOIN clients direct_client
                ON df.content_type = 'client'
               AND direct_client.legacy_client_id = df.legacy_content_id
            INNER JOIN shipments s
                ON s.legacy_bl_id = c.legacy_bl_id
                OR s.legacy_client_id = direct_client.legacy_client_id
            INNER JOIN bills_of_lading b ON b.legacy_bl_id = s.legacy_bl_id
            LEFT JOIN containers c_fallback ON c_fallback.legacy_bl_id = s.legacy_bl_id
            INNER JOIN clients cl ON cl.legacy_client_id = s.legacy_client_id
            {where_clause}
        """

    def _missing_documents_count_query(self, filters: ShipmentListFilters) -> str:
        return f"SELECT COUNT(*) {self._missing_documents_base_query(filters)}"

    def _missing_documents_query(self, filters: ShipmentListFilters) -> str:
        return f"""
            SELECT
                s.legacy_bl_id,
                COALESCE(c.legacy_container_id, c_fallback.legacy_container_id) AS legacy_container_id,
                cl.legacy_client_id,
                b.bl_number,
                COALESCE(c.container_number, c_fallback.container_number) AS container_number,
                cl.name AS client_name,
                s.carrier_name,
                s.scheduled_eta,
                COALESCE(c.status_code, c_fallback.status_code) AS status_code,
                COALESCE(c.status_name, c_fallback.status_name) AS status_name,
                df.content_type,
                df.document_type,
                df.original_name,
                df.storage_name,
                df.public_url,
                CASE
                    WHEN s.delivered_document_at IS NULL
                      OR COALESCE(c.status_code, c_fallback.status_code) IN ('EN_MAR', 'DESCARGA', 'AFORO')
                    THEN 'alta'
                    WHEN s.actual_eta IS NULL THEN 'media'
                    ELSE 'baja'
                END AS priority
            {self._missing_documents_base_query(filters)}
            ORDER BY
                CASE
                    WHEN s.delivered_document_at IS NULL
                      OR COALESCE(c.status_code, c_fallback.status_code) IN ('EN_MAR', 'DESCARGA', 'AFORO')
                    THEN 1
                    WHEN s.actual_eta IS NULL THEN 2
                    ELSE 3
                END,
                s.scheduled_eta DESC NULLS LAST,
                b.bl_number ASC
            LIMIT :limit OFFSET :offset
        """
