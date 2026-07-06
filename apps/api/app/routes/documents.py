from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.repository import DocumentRepository
from app.db.session import get_db
from app.schemas.documents import (
    DocumentCreateMetadata,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
    PresignedUrlResponse,
)
from app.schemas.ingest import EmbedTriggerResponse, IngestTriggerResponse
from app.routes.ingest_trigger import trigger_document_ingest
from app.routes.embed_trigger import trigger_document_embed
from app.storage.blob import (
    build_raw_blob_key,
    generate_blob_sas_url,
    sha256_hex,
    upload_bytes,
)

router = APIRouter(prefix="/v1/documents", tags=["documents"])

MAX_UPLOAD_BYTES = 50 * 1024 * 1024


def get_document_repository(session: AsyncSession = Depends(get_db)) -> DocumentRepository:
    return DocumentRepository(session)


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    issuer: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: DocumentRepository = Depends(get_document_repository),
) -> DocumentListResponse:
    items, total = await repo.list_documents(issuer=issuer, limit=limit, offset=offset)
    return DocumentListResponse(
        items=[DocumentResponse.model_validate(doc) for doc in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: UUID,
    repo: DocumentRepository = Depends(get_document_repository),
) -> DocumentResponse:
    document = await repo.get_by_id(document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="document_not_found")
    return DocumentResponse.model_validate(document)


@router.get("/{document_id}/preview-url", response_model=PresignedUrlResponse)
async def get_document_preview_url(
    document_id: UUID,
    repo: DocumentRepository = Depends(get_document_repository),
) -> PresignedUrlResponse:
    document = await repo.get_by_id(document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="document_not_found")

    url = generate_blob_sas_url(key=document.s3_key)
    return PresignedUrlResponse(
        document_id=document.id,
        url=url,
        expires_in_seconds=settings.azure_sas_expiry_seconds,
    )


@router.post(
    "/{document_id}/ingest",
    response_model=IngestTriggerResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def ingest_document(
    document_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> IngestTriggerResponse:
    job_id, job_status = await trigger_document_ingest(session, document_id)
    return IngestTriggerResponse(
        job_id=job_id,
        document_id=document_id,
        status=job_status,
    )


@router.post(
    "/{document_id}/embed",
    response_model=EmbedTriggerResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def embed_document_route(
    document_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> EmbedTriggerResponse:
    job_status = await trigger_document_embed(session, document_id)
    return EmbedTriggerResponse(
        document_id=document_id,
        status=job_status,
    )


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    doc_id: str = Form(...),
    issuer: str = Form(...),
    title: str = Form(...),
    language: str = Form(default="en"),
    repo: DocumentRepository = Depends(get_document_repository),
    session: AsyncSession = Depends(get_db),
) -> DocumentUploadResponse:
    metadata = DocumentCreateMetadata(
        doc_id=doc_id,
        issuer=issuer,
        title=title,
        language=language,
    )

    if file.content_type not in (None, "application/pdf", "application/octet-stream"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="invalid_content_type_expected_pdf",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="empty_file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="file_too_large")

    blob_key = build_raw_blob_key(metadata.issuer, metadata.doc_id)
    checksum = sha256_hex(data)

    existing = await repo.get_by_s3_key(blob_key)
    if existing is not None:
        if existing.checksum == checksum:
            return DocumentUploadResponse(
                document=DocumentResponse.model_validate(existing),
                created=False,
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="document_id_exists_with_different_checksum",
        )

    upload_bytes(key=blob_key, data=data)
    document = await repo.create(
        s3_key=blob_key,
        issuer=metadata.issuer,
        title=metadata.title,
        language=metadata.language,
        checksum=checksum,
    )
    await trigger_document_ingest(session, document.id)
    return DocumentUploadResponse(document=DocumentResponse.model_validate(document))
