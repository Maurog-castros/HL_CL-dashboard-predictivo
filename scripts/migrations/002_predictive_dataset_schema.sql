CREATE TABLE IF NOT EXISTS clients (
    legacy_client_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    status VARCHAR(30) NULL,
    tax_id VARCHAR(40) NULL,
    email VARCHAR(255) NULL,
    phone VARCHAR(40) NULL,
    business_activity TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS shipments (
    shipment_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    legacy_bl_id BIGINT NOT NULL UNIQUE,
    legacy_client_id BIGINT NOT NULL REFERENCES clients (legacy_client_id),
    bl_number VARCHAR(40) NOT NULL UNIQUE,
    scheduled_eta DATE NULL,
    actual_eta DATE NULL,
    delivered_document_at DATE NULL,
    port_code VARCHAR(40) NULL,
    port_name TEXT NULL,
    vessel_name TEXT NULL,
    carrier_name TEXT NULL,
    agency_name TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS bills_of_lading (
    legacy_bl_id BIGINT PRIMARY KEY REFERENCES shipments (legacy_bl_id),
    bl_number VARCHAR(40) NOT NULL UNIQUE,
    emission_at_destination BOOLEAN NOT NULL DEFAULT FALSE,
    warehouse_change BOOLEAN NOT NULL DEFAULT FALSE,
    legacy_created_at TIMESTAMPTZ NULL,
    legacy_updated_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS containers (
    legacy_container_id BIGINT PRIMARY KEY,
    legacy_bl_id BIGINT NOT NULL REFERENCES bills_of_lading (legacy_bl_id),
    container_number VARCHAR(20) NOT NULL,
    status_code VARCHAR(80) NULL,
    status_name VARCHAR(120) NULL,
    inspection_required BOOLEAN NOT NULL DEFAULT FALSE,
    dispatch_reference VARCHAR(120) NULL,
    remittance_amount NUMERIC(15, 2) NULL,
    delivered_at TIMESTAMPTZ NULL,
    remittance_paid BOOLEAN NOT NULL DEFAULT FALSE,
    duty_paid BOOLEAN NOT NULL DEFAULT FALSE,
    duty_date DATE NULL,
    guarantee_required BOOLEAN NOT NULL DEFAULT FALSE,
    reviewed BOOLEAN NOT NULL DEFAULT FALSE,
    transport_amount NUMERIC(15, 2) NULL,
    transport_paid BOOLEAN NOT NULL DEFAULT FALSE,
    transport_note TEXT NULL,
    payment_closed BOOLEAN NOT NULL DEFAULT FALSE,
    carrier_value INTEGER NULL,
    legacy_created_at TIMESTAMPTZ NULL,
    legacy_updated_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_containers_legacy_bl_id
    ON containers (legacy_bl_id);

CREATE INDEX IF NOT EXISTS idx_containers_number
    ON containers (container_number);

CREATE TABLE IF NOT EXISTS document_files (
    file_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    content_type VARCHAR(30) NOT NULL,
    legacy_content_id BIGINT NOT NULL,
    document_type VARCHAR(80) NULL,
    original_name TEXT NULL,
    storage_name TEXT NOT NULL,
    public_url TEXT NOT NULL,
    exists_in_upload_index BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (content_type, legacy_content_id, storage_name)
);

CREATE INDEX IF NOT EXISTS idx_document_files_content
    ON document_files (content_type, legacy_content_id);

CREATE TABLE IF NOT EXISTS processed_documents (
    processed_document_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    file_id UUID NOT NULL REFERENCES document_files (file_id),
    processing_status VARCHAR(30) NOT NULL DEFAULT 'pending',
    parser_name VARCHAR(80) NULL,
    extracted_text_path TEXT NULL,
    extracted_json_path TEXT NULL,
    error_message TEXT NULL,
    processed_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS predictions (
    prediction_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    legacy_bl_id BIGINT NULL REFERENCES bills_of_lading (legacy_bl_id),
    legacy_container_id BIGINT NULL REFERENCES containers (legacy_container_id),
    prediction_type VARCHAR(80) NOT NULL,
    score NUMERIC(8, 6) NULL,
    label VARCHAR(80) NULL,
    model_name VARCHAR(120) NULL,
    model_version VARCHAR(80) NULL,
    features JSONB NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_predictions_bl_container
    ON predictions (legacy_bl_id, legacy_container_id);

CREATE TABLE IF NOT EXISTS training_datasets (
    training_dataset_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    dataset_name VARCHAR(160) NOT NULL,
    source_path TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    quality_report JSONB NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (dataset_name, source_path)
);
