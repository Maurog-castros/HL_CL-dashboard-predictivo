"""Export BL, container, client, and upload metadata for predictive dashboards."""

from __future__ import annotations

import argparse
import csv
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin
from urllib.request import Request, urlopen

import pymysql
from pymysql.connections import Connection

LOGGER = logging.getLogger("export_predictive_dataset")
DEFAULT_UPLOADS_URL = "https://h-l.cl/uploads/"
DEFAULT_OUTPUT = Path("datasets/processed/bl_containers_clients.csv")


class UploadIndexParser(HTMLParser):
    """Extract href values from an Apache/cPanel autoindex page."""

    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return

        for key, value in attrs:
            if key == "href" and value:
                self.hrefs.append(value)


@dataclass(frozen=True)
class LegacyDatabaseSettings:
    host: str
    username: str
    password: str
    database: str
    port: int

    @classmethod
    def from_env_file(cls, env_path: Path) -> LegacyDatabaseSettings:
        values = load_env_file(env_path)
        missing = [
            key
            for key in ("DB_HOSTNAME", "DB_USERNAME", "DB_PASSWORD", "DB_DATABASE")
            if not values.get(key)
        ]
        if missing:
            raise ValueError(f"Missing required .env keys: {', '.join(missing)}")

        return cls(
            host=values["DB_HOSTNAME"],
            username=values["DB_USERNAME"],
            password=values["DB_PASSWORD"],
            database=values["DB_DATABASE"],
            port=int(values.get("DB_PORT") or 3306),
        )


def load_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        raise FileNotFoundError(f"Env file not found: {path}")

    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")

    return values


def open_connection(settings: LegacyDatabaseSettings) -> Connection:
    return pymysql.connect(
        host=settings.host,
        user=settings.username,
        password=settings.password,
        database=settings.database,
        port=settings.port,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=15,
        read_timeout=120,
    )


def fetch_upload_index(upload_url: str, timeout_seconds: int = 60) -> set[str]:
    request = Request(upload_url, headers={"User-Agent": "hl-predictive-export/1.0"})
    with urlopen(request, timeout=timeout_seconds) as response:
        content = response.read().decode("utf-8", errors="replace")

    parser = UploadIndexParser()
    parser.feed(content)

    filenames: set[str] = set()
    for href in parser.hrefs:
        name = unquote(href.rstrip("/").split("/")[-1])
        if not name or name in {".", ".."}:
            continue
        if name.startswith("?") or name == "Parent Directory":
            continue
        filenames.add(name)

    return filenames


def build_query(limit: int | None) -> str:
    limit_clause = "" if limit is None else "LIMIT %(limit)s"
    return f"""
        SELECT
            b.bl_id,
            b.numero_bl,
            b.fecha_programada,
            b.fecha_real,
            b.documento_entregado_en,
            b.emision_destino,
            b.cambio_almacen,
            b.created_at AS bl_created_at,
            b.updated_at AS bl_updated_at,

            c.contenedor_id,
            c.numero_contenedor,
            c.aforo,
            c.despacho,
            c.remesa_monto,
            c.fecha_entrega,
            c.pago_remesa,
            c.pago_derecho,
            c.fecha_derecho,
            c.garantia,
            c.revisado,
            c.transporte_monto,
            c.transporte_pagado,
            c.transporte_observacion,
            c.pago_finalizado,
            c.valor_transportista,
            c.created_at AS contenedor_created_at,
            c.updated_at AS contenedor_updated_at,

            ec.codigo AS estado_codigo,
            ec.nombre AS estado_nombre,
            cl.client_id,
            cl.estado AS cliente_estado,
            p.rut AS cliente_rut,
            p.email AS cliente_email,
            p.phone AS cliente_phone,
            COALESCE(pj.razon_social, pj.nombre_fantasia, pn.nombres) AS cliente_nombre,
            pj.giro AS cliente_giro,

            pt.codigo AS puerto_codigo,
            pt.nombre AS puerto_nombre,
            bu.nombre AS buque_nombre,
            nv.nombre AS naviera_nombre,
            ag.nombre AS agencia_nombre,

            COALESCE(container_docs.document_count, 0) AS container_document_count,
            container_docs.storage_names AS container_document_names,
            container_docs.original_names AS container_document_original_names,
            container_docs.document_types AS container_document_types,

            COALESCE(client_docs.document_count, 0) AS client_document_count,
            client_docs.storage_names AS client_document_names,
            client_docs.original_names AS client_document_original_names,
            client_docs.document_types AS client_document_types
        FROM contenedores c
        INNER JOIN bls b ON b.bl_id = c.bl_id
        INNER JOIN clients cl ON cl.client_id = b.client_id
        INNER JOIN personas p ON p.persona_id = cl.persona_id
        LEFT JOIN personas_juridicas pj ON pj.persona_id = p.persona_id
        LEFT JOIN personas_naturales pn ON pn.persona_id = p.persona_id
        LEFT JOIN estados_contenedor ec ON ec.estado_id = c.estado_id
        LEFT JOIN puertos pt ON pt.puerto_id = b.puerto_id
        LEFT JOIN buques bu ON bu.buque_id = b.buque_id
        LEFT JOIN navieras nv ON nv.naviera_id = b.naviera_id
        LEFT JOIN agencias ag ON ag.agencia_id = b.agencia_id
        LEFT JOIN (
            SELECT
                a.contenido_id,
                COUNT(*) AS document_count,
                GROUP_CONCAT(a.nombre_storage ORDER BY a.archivo_id SEPARATOR '|') AS storage_names,
                GROUP_CONCAT(a.nombre_original ORDER BY a.archivo_id SEPARATOR '|') AS original_names,
                GROUP_CONCAT(td.codigo ORDER BY a.archivo_id SEPARATOR '|') AS document_types
            FROM archivos a
            INNER JOIN tipo_contenido_ui tc
                ON tc.tipo_contenido_id = a.tipo_contenido_id
               AND tc.codigo = 'contenedor'
            LEFT JOIN tipos_documento td ON td.tipo_documento_id = a.tipo_documento_id
            GROUP BY a.contenido_id
        ) container_docs ON container_docs.contenido_id = c.contenedor_id
        LEFT JOIN (
            SELECT
                a.contenido_id,
                COUNT(*) AS document_count,
                GROUP_CONCAT(a.nombre_storage ORDER BY a.archivo_id SEPARATOR '|') AS storage_names,
                GROUP_CONCAT(a.nombre_original ORDER BY a.archivo_id SEPARATOR '|') AS original_names,
                GROUP_CONCAT(td.codigo ORDER BY a.archivo_id SEPARATOR '|') AS document_types
            FROM archivos a
            INNER JOIN tipo_contenido_ui tc
                ON tc.tipo_contenido_id = a.tipo_contenido_id
               AND tc.codigo = 'client'
            LEFT JOIN tipos_documento td ON td.tipo_documento_id = a.tipo_documento_id
            GROUP BY a.contenido_id
        ) client_docs ON client_docs.contenido_id = cl.client_id
        ORDER BY b.fecha_programada DESC, b.bl_id DESC, c.contenedor_id ASC
        {limit_clause}
    """


def fetch_rows(connection: Connection, limit: int | None) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute("SET SESSION group_concat_max_len = 1048576")
        cursor.execute(build_query(limit), {"limit": limit})
        return list(cursor.fetchall())


def split_names(value: str | None) -> list[str]:
    if not value:
        return []
    return [item for item in value.split("|") if item]


def build_urls(names: Iterable[str], upload_url: str) -> list[str]:
    return [urljoin(upload_url, name) for name in names]


def normalize_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def enrich_rows(
    rows: Iterable[dict[str, Any]],
    upload_url: str,
    indexed_files: set[str] | None,
) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []

    for row in rows:
        output = {key: normalize_value(value) for key, value in row.items()}
        container_names = split_names(row.get("container_document_names"))
        client_names = split_names(row.get("client_document_names"))
        all_names = container_names + client_names

        output["container_document_urls"] = "|".join(build_urls(container_names, upload_url))
        output["client_document_urls"] = "|".join(build_urls(client_names, upload_url))

        if indexed_files is None:
            output["missing_upload_documents"] = ""
            output["upload_index_checked"] = "0"
        else:
            missing = [name for name in all_names if name not in indexed_files]
            output["missing_upload_documents"] = "|".join(missing)
            output["upload_index_checked"] = "1"

        enriched.append(output)

    return enriched


def write_csv(rows: list[dict[str, Any]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not rows:
        output_path.write_text("", encoding="utf-8")
        return

    fieldnames = list(rows[0].keys())
    with output_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Exporta dataset predictivo BL/contenedores/clientes desde HL legacy."
    )
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--uploads-url", default=DEFAULT_UPLOADS_URL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--skip-upload-index", action="store_true")
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()

    settings = LegacyDatabaseSettings.from_env_file(args.env_file)
    indexed_files: set[str] | None = None

    if not args.skip_upload_index:
        LOGGER.info("Leyendo indice de documentos: %s", args.uploads_url)
        indexed_files = fetch_upload_index(args.uploads_url)
        LOGGER.info("Documentos detectados en uploads: %s", len(indexed_files))

    LOGGER.info("Conectando a MySQL legacy: %s/%s", settings.host, settings.database)
    with open_connection(settings) as connection:
        rows = fetch_rows(connection, args.limit)

    enriched = enrich_rows(rows, args.uploads_url, indexed_files)
    write_csv(enriched, args.output)
    missing_count = sum(1 for row in enriched if row.get("missing_upload_documents"))

    LOGGER.info("Filas exportadas: %s", len(enriched))
    LOGGER.info("Filas con documentos faltantes en uploads: %s", missing_count)
    LOGGER.info("CSV generado: %s", args.output)


if __name__ == "__main__":
    main()
