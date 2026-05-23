CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'document_status') THEN
        CREATE TYPE document_status AS ENUM (
            'RECEIVED',
            'PROCESSING',
            'EXTRACTED',
            'FAILED'
        );
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS bill_of_lading_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    file_name VARCHAR(255) NOT NULL,
    storage_key VARCHAR(512) NOT NULL UNIQUE,
    status document_status NOT NULL DEFAULT 'RECEIVED',
    error_message TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_bl_documents_status
    ON bill_of_lading_documents (status);

CREATE INDEX IF NOT EXISTS idx_bl_documents_created_at
    ON bill_of_lading_documents (created_at);
