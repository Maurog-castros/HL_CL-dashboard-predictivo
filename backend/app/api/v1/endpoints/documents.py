"""Bill of Lading document endpoints."""

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db_session
from backend.app.models.document import BillOfLadingDocument
from backend.app.schemas.documents import DocumentCreateRequest, DocumentResponse

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.post(
    "",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar metadata de documento BL",
)
async def create_document(
    request: DocumentCreateRequest,
    session: AsyncSession = Depends(get_db_session),
) -> BillOfLadingDocument:
    document = BillOfLadingDocument(
        file_name=request.file_name,
        storage_key=request.storage_key,
    )
    session.add(document)

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        logger.warning("document_storage_key_conflict", storage_key=request.storage_key)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="storage_key_already_exists",
        ) from exc

    await session.refresh(document)
    logger.info("document_registered", document_id=str(document.id))
    return document


@router.get("/{document_id}", response_model=DocumentResponse, summary="Consultar documento BL")
async def get_document(
    document_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> BillOfLadingDocument:
    result = await session.execute(
        select(BillOfLadingDocument).where(BillOfLadingDocument.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="document_not_found",
        )

    return document
