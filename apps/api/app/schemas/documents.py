from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    id: UUID
    s3_key: str
    issuer: str
    title: str
    language: str
    checksum: str | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    limit: int
    offset: int


class PresignedUrlResponse(BaseModel):
    document_id: UUID
    url: str
    expires_in_seconds: int


class DocumentUploadResponse(BaseModel):
    document: DocumentResponse
    created: bool = True


class DocumentCreateMetadata(BaseModel):
    doc_id: str = Field(..., min_length=1, max_length=128, pattern=r"^[a-z0-9-]+$")
    issuer: str = Field(..., min_length=1, max_length=32)
    title: str = Field(..., min_length=1, max_length=512)
    language: str = Field(default="en", min_length=2, max_length=8)
