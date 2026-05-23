from scripts.load_predictive_dataset import build_quality_report, document_records


def test_quality_report_counts_missing_dates_and_uploads() -> None:
    rows = [
        {
            "numero_bl": "BL1",
            "numero_contenedor": "CONT1",
            "client_id": "10",
            "fecha_programada": "",
            "fecha_real": "",
            "documento_entregado_en": "",
            "missing_upload_documents": "missing.pdf",
        },
        {
            "numero_bl": "BL1",
            "numero_contenedor": "CONT2",
            "client_id": "10",
            "fecha_programada": "2026-05-20",
            "fecha_real": "",
            "documento_entregado_en": "2026-05-21",
            "missing_upload_documents": "",
        },
    ]

    report = build_quality_report(rows)

    assert report["row_count"] == 2
    assert report["unique_bls"] == 1
    assert report["duplicate_bl_numbers"] == ["BL1"]
    assert report["rows_without_scheduled_eta"] == 1
    assert report["rows_with_missing_upload_documents"] == 1


def test_document_records_marks_missing_upload_index() -> None:
    row = {
        "contenedor_id": "100",
        "client_id": "200",
        "container_document_names": "ok.pdf|missing.pdf",
        "container_document_original_names": "OK|Missing",
        "container_document_types": "FACTURA|OTRO",
        "container_document_urls": "https://h-l.cl/uploads/ok.pdf|https://h-l.cl/uploads/missing.pdf",
        "client_document_names": "",
        "client_document_original_names": "",
        "client_document_types": "",
        "client_document_urls": "",
        "missing_upload_documents": "missing.pdf",
    }

    records = document_records(row)

    assert len(records) == 2
    assert records[0]["exists_in_upload_index"] is True
    assert records[1]["exists_in_upload_index"] is False
