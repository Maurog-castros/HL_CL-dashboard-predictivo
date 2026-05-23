"""Load the predictive CSV into PostgreSQL with idempotent upserts."""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, text

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings  # noqa: E402

LOGGER = logging.getLogger("load_predictive_dataset")
DEFAULT_INPUT = Path("datasets/processed/bl_containers_clients.csv")
DEFAULT_REPORT = Path("datasets/processed/data_quality_report.json")


def empty_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def to_int(value: str | None) -> int | None:
    normalized = empty_to_none(value)
    return int(normalized) if normalized is not None else None


def to_bool(value: str | None) -> bool:
    normalized = (value or "").strip().lower()
    return normalized in {"1", "true", "yes", "y", "si", "sí"}


def to_decimal_string(value: str | None) -> str | None:
    return empty_to_none(value)


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {path}")

    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def split_pipe(value: str | None) -> list[str]:
    if not value:
        return []
    return [item for item in value.split("|") if item]


def build_quality_report(rows: list[dict[str, str]]) -> dict[str, Any]:
    bl_counter = Counter(empty_to_none(row.get("numero_bl")) for row in rows)
    container_counter = Counter(empty_to_none(row.get("numero_contenedor")) for row in rows)
    client_counter = Counter(empty_to_none(row.get("client_id")) for row in rows)

    missing_upload_rows = sum(1 for row in rows if empty_to_none(row.get("missing_upload_documents")))
    rows_without_client = sum(1 for row in rows if not empty_to_none(row.get("client_id")))
    rows_without_bl = sum(1 for row in rows if not empty_to_none(row.get("numero_bl")))
    rows_without_container = sum(1 for row in rows if not empty_to_none(row.get("numero_contenedor")))
    rows_without_scheduled_eta = sum(1 for row in rows if not empty_to_none(row.get("fecha_programada")))
    rows_without_actual_eta = sum(1 for row in rows if not empty_to_none(row.get("fecha_real")))
    rows_without_delivered_document = sum(
        1 for row in rows if not empty_to_none(row.get("documento_entregado_en"))
    )

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "row_count": len(rows),
        "unique_bls": sum(1 for key in bl_counter if key),
        "unique_containers": sum(1 for key in container_counter if key),
        "unique_clients": sum(1 for key in client_counter if key),
        "duplicate_bl_numbers": sorted(
            key for key, count in bl_counter.items() if key and count > 1
        ),
        "duplicate_container_numbers": sorted(
            key for key, count in container_counter.items() if key and count > 1
        ),
        "rows_without_client": rows_without_client,
        "rows_without_bl": rows_without_bl,
        "rows_without_container": rows_without_container,
        "rows_without_scheduled_eta": rows_without_scheduled_eta,
        "rows_without_actual_eta": rows_without_actual_eta,
        "rows_without_delivered_document": rows_without_delivered_document,
        "rows_with_missing_upload_documents": missing_upload_rows,
    }


def apply_migrations(engine: Engine) -> None:
    migrations_dir = Path("scripts/migrations")
    with engine.begin() as connection:
        for migration in sorted(migrations_dir.glob("*.sql")):
            LOGGER.info("Aplicando migracion: %s", migration)
            connection.exec_driver_sql(migration.read_text(encoding="utf-8"))


def document_records(row: dict[str, str]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    missing = set(split_pipe(row.get("missing_upload_documents")))

    sources = [
        (
            "contenedor",
            to_int(row.get("contenedor_id")),
            split_pipe(row.get("container_document_names")),
            split_pipe(row.get("container_document_original_names")),
            split_pipe(row.get("container_document_types")),
            split_pipe(row.get("container_document_urls")),
        ),
        (
            "client",
            to_int(row.get("client_id")),
            split_pipe(row.get("client_document_names")),
            split_pipe(row.get("client_document_original_names")),
            split_pipe(row.get("client_document_types")),
            split_pipe(row.get("client_document_urls")),
        ),
    ]

    for content_type, content_id, names, originals, document_types, urls in sources:
        if content_id is None:
            continue

        for index, storage_name in enumerate(names):
            url = urls[index] if index < len(urls) else ""
            records.append(
                {
                    "content_type": content_type,
                    "legacy_content_id": content_id,
                    "document_type": document_types[index] if index < len(document_types) else None,
                    "original_name": originals[index] if index < len(originals) else None,
                    "storage_name": storage_name,
                    "public_url": url,
                    "exists_in_upload_index": storage_name not in missing,
                }
            )

    return records


UPSERT_CLIENT = text(
    """
    INSERT INTO clients (
        legacy_client_id, name, status, tax_id, email, phone, business_activity, updated_at
    )
    VALUES (
        :legacy_client_id, :name, :status, :tax_id, :email, :phone, :business_activity, NOW()
    )
    ON CONFLICT (legacy_client_id) DO UPDATE SET
        name = EXCLUDED.name,
        status = EXCLUDED.status,
        tax_id = EXCLUDED.tax_id,
        email = EXCLUDED.email,
        phone = EXCLUDED.phone,
        business_activity = EXCLUDED.business_activity,
        updated_at = NOW()
    """
)

UPSERT_SHIPMENT = text(
    """
    INSERT INTO shipments (
        legacy_bl_id, legacy_client_id, bl_number, scheduled_eta, actual_eta,
        delivered_document_at, port_code, port_name, vessel_name, carrier_name,
        agency_name, updated_at
    )
    VALUES (
        :legacy_bl_id, :legacy_client_id, :bl_number, :scheduled_eta, :actual_eta,
        :delivered_document_at, :port_code, :port_name, :vessel_name, :carrier_name,
        :agency_name, NOW()
    )
    ON CONFLICT (legacy_bl_id) DO UPDATE SET
        legacy_client_id = EXCLUDED.legacy_client_id,
        bl_number = EXCLUDED.bl_number,
        scheduled_eta = EXCLUDED.scheduled_eta,
        actual_eta = EXCLUDED.actual_eta,
        delivered_document_at = EXCLUDED.delivered_document_at,
        port_code = EXCLUDED.port_code,
        port_name = EXCLUDED.port_name,
        vessel_name = EXCLUDED.vessel_name,
        carrier_name = EXCLUDED.carrier_name,
        agency_name = EXCLUDED.agency_name,
        updated_at = NOW()
    """
)

UPSERT_BILL = text(
    """
    INSERT INTO bills_of_lading (
        legacy_bl_id, bl_number, emission_at_destination, warehouse_change,
        legacy_created_at, legacy_updated_at, updated_at
    )
    VALUES (
        :legacy_bl_id, :bl_number, :emission_at_destination, :warehouse_change,
        :legacy_created_at, :legacy_updated_at, NOW()
    )
    ON CONFLICT (legacy_bl_id) DO UPDATE SET
        bl_number = EXCLUDED.bl_number,
        emission_at_destination = EXCLUDED.emission_at_destination,
        warehouse_change = EXCLUDED.warehouse_change,
        legacy_created_at = EXCLUDED.legacy_created_at,
        legacy_updated_at = EXCLUDED.legacy_updated_at,
        updated_at = NOW()
    """
)

UPSERT_CONTAINER = text(
    """
    INSERT INTO containers (
        legacy_container_id, legacy_bl_id, container_number, status_code, status_name,
        inspection_required, dispatch_reference, remittance_amount, delivered_at,
        remittance_paid, duty_paid, duty_date, guarantee_required, reviewed,
        transport_amount, transport_paid, transport_note, payment_closed,
        carrier_value, legacy_created_at, legacy_updated_at, updated_at
    )
    VALUES (
        :legacy_container_id, :legacy_bl_id, :container_number, :status_code, :status_name,
        :inspection_required, :dispatch_reference, :remittance_amount, :delivered_at,
        :remittance_paid, :duty_paid, :duty_date, :guarantee_required, :reviewed,
        :transport_amount, :transport_paid, :transport_note, :payment_closed,
        :carrier_value, :legacy_created_at, :legacy_updated_at, NOW()
    )
    ON CONFLICT (legacy_container_id) DO UPDATE SET
        legacy_bl_id = EXCLUDED.legacy_bl_id,
        container_number = EXCLUDED.container_number,
        status_code = EXCLUDED.status_code,
        status_name = EXCLUDED.status_name,
        inspection_required = EXCLUDED.inspection_required,
        dispatch_reference = EXCLUDED.dispatch_reference,
        remittance_amount = EXCLUDED.remittance_amount,
        delivered_at = EXCLUDED.delivered_at,
        remittance_paid = EXCLUDED.remittance_paid,
        duty_paid = EXCLUDED.duty_paid,
        duty_date = EXCLUDED.duty_date,
        guarantee_required = EXCLUDED.guarantee_required,
        reviewed = EXCLUDED.reviewed,
        transport_amount = EXCLUDED.transport_amount,
        transport_paid = EXCLUDED.transport_paid,
        transport_note = EXCLUDED.transport_note,
        payment_closed = EXCLUDED.payment_closed,
        carrier_value = EXCLUDED.carrier_value,
        legacy_created_at = EXCLUDED.legacy_created_at,
        legacy_updated_at = EXCLUDED.legacy_updated_at,
        updated_at = NOW()
    """
)

UPSERT_DOCUMENT_FILE = text(
    """
    INSERT INTO document_files (
        content_type, legacy_content_id, document_type, original_name, storage_name,
        public_url, exists_in_upload_index, updated_at
    )
    VALUES (
        :content_type, :legacy_content_id, :document_type, :original_name, :storage_name,
        :public_url, :exists_in_upload_index, NOW()
    )
    ON CONFLICT (content_type, legacy_content_id, storage_name) DO UPDATE SET
        document_type = EXCLUDED.document_type,
        original_name = EXCLUDED.original_name,
        public_url = EXCLUDED.public_url,
        exists_in_upload_index = EXCLUDED.exists_in_upload_index,
        updated_at = NOW()
    """
)

UPSERT_TRAINING_DATASET = text(
    """
    INSERT INTO training_datasets (
        dataset_name, source_path, row_count, quality_report, generated_at
    )
    VALUES (
        :dataset_name, :source_path, :row_count, CAST(:quality_report AS jsonb), NOW()
    )
    ON CONFLICT (dataset_name, source_path) DO UPDATE SET
        row_count = EXCLUDED.row_count,
        quality_report = EXCLUDED.quality_report,
        generated_at = NOW()
    """
)


def upsert_rows(engine: Engine, rows: list[dict[str, str]], source_path: Path) -> None:
    quality_report = build_quality_report(rows)

    with engine.begin() as connection:
        for row in rows:
            legacy_client_id = to_int(row.get("client_id"))
            legacy_bl_id = to_int(row.get("bl_id"))
            legacy_container_id = to_int(row.get("contenedor_id"))

            if legacy_client_id is None or legacy_bl_id is None or legacy_container_id is None:
                LOGGER.warning("Fila omitida por llaves legacy incompletas: %s", row)
                continue

            connection.execute(
                UPSERT_CLIENT,
                {
                    "legacy_client_id": legacy_client_id,
                    "name": empty_to_none(row.get("cliente_nombre")) or "CLIENTE SIN NOMBRE",
                    "status": empty_to_none(row.get("cliente_estado")),
                    "tax_id": empty_to_none(row.get("cliente_rut")),
                    "email": empty_to_none(row.get("cliente_email")),
                    "phone": empty_to_none(row.get("cliente_phone")),
                    "business_activity": empty_to_none(row.get("cliente_giro")),
                },
            )
            connection.execute(
                UPSERT_SHIPMENT,
                {
                    "legacy_bl_id": legacy_bl_id,
                    "legacy_client_id": legacy_client_id,
                    "bl_number": empty_to_none(row.get("numero_bl")) or f"BL-{legacy_bl_id}",
                    "scheduled_eta": empty_to_none(row.get("fecha_programada")),
                    "actual_eta": empty_to_none(row.get("fecha_real")),
                    "delivered_document_at": empty_to_none(row.get("documento_entregado_en")),
                    "port_code": empty_to_none(row.get("puerto_codigo")),
                    "port_name": empty_to_none(row.get("puerto_nombre")),
                    "vessel_name": empty_to_none(row.get("buque_nombre")),
                    "carrier_name": empty_to_none(row.get("naviera_nombre")),
                    "agency_name": empty_to_none(row.get("agencia_nombre")),
                },
            )
            connection.execute(
                UPSERT_BILL,
                {
                    "legacy_bl_id": legacy_bl_id,
                    "bl_number": empty_to_none(row.get("numero_bl")) or f"BL-{legacy_bl_id}",
                    "emission_at_destination": to_bool(row.get("emision_destino")),
                    "warehouse_change": to_bool(row.get("cambio_almacen")),
                    "legacy_created_at": empty_to_none(row.get("bl_created_at")),
                    "legacy_updated_at": empty_to_none(row.get("bl_updated_at")),
                },
            )
            connection.execute(
                UPSERT_CONTAINER,
                {
                    "legacy_container_id": legacy_container_id,
                    "legacy_bl_id": legacy_bl_id,
                    "container_number": (
                        empty_to_none(row.get("numero_contenedor"))
                        or f"CONT-{legacy_container_id}"
                    ),
                    "status_code": empty_to_none(row.get("estado_codigo")),
                    "status_name": empty_to_none(row.get("estado_nombre")),
                    "inspection_required": to_bool(row.get("aforo")),
                    "dispatch_reference": empty_to_none(row.get("despacho")),
                    "remittance_amount": to_decimal_string(row.get("remesa_monto")),
                    "delivered_at": empty_to_none(row.get("fecha_entrega")),
                    "remittance_paid": to_bool(row.get("pago_remesa")),
                    "duty_paid": to_bool(row.get("pago_derecho")),
                    "duty_date": empty_to_none(row.get("fecha_derecho")),
                    "guarantee_required": to_bool(row.get("garantia")),
                    "reviewed": to_bool(row.get("revisado")),
                    "transport_amount": to_decimal_string(row.get("transporte_monto")),
                    "transport_paid": to_bool(row.get("transporte_pagado")),
                    "transport_note": empty_to_none(row.get("transporte_observacion")),
                    "payment_closed": to_bool(row.get("pago_finalizado")),
                    "carrier_value": to_int(row.get("valor_transportista")),
                    "legacy_created_at": empty_to_none(row.get("contenedor_created_at")),
                    "legacy_updated_at": empty_to_none(row.get("contenedor_updated_at")),
                },
            )

            for record in document_records(row):
                connection.execute(UPSERT_DOCUMENT_FILE, record)

        connection.execute(
            UPSERT_TRAINING_DATASET,
            {
                "dataset_name": "bl_containers_clients",
                "source_path": str(source_path),
                "row_count": len(rows),
                "quality_report": json.dumps(quality_report, ensure_ascii=False),
            },
        )


def write_quality_report(report: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Carga el CSV predictivo en PostgreSQL con upserts idempotentes."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--quality-report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--database-url", default=settings.DATABASE_SYNC_URL)
    parser.add_argument("--skip-migrations", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    rows = read_csv(args.input)
    report = build_quality_report(rows)
    write_quality_report(report, args.quality_report)

    LOGGER.info("Filas leidas: %s", len(rows))
    LOGGER.info("Reporte de calidad: %s", args.quality_report)

    if args.dry_run:
        LOGGER.info("Dry-run activo: no se cargara PostgreSQL")
        return

    engine = create_engine(args.database_url, pool_pre_ping=True)

    if not args.skip_migrations:
        apply_migrations(engine)

    upsert_rows(engine, rows, args.input)
    LOGGER.info("Carga PostgreSQL completada")


if __name__ == "__main__":
    main()
