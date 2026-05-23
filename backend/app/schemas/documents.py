"""Schemas for document ingestion and status responses."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.models.document import DocumentStatus


class DocumentCreateRequest(BaseModel):
    """Metadata required to register a BL document."""

    file_name: str = Field(min_length=1, max_length=255)
    storage_key: str = Field(min_length=1, max_length=512)


class DocumentResponse(BaseModel):
    """Public document metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    file_name: str
    storage_key: str
    status: DocumentStatus
    error_message: str | None
    created_at: datetime
    updated_at: datetime
