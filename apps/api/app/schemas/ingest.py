from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class IngestJobResponse(BaseModel):
    id: UUID
    document_id: UUID
    status: str
    failure_stage: str | None
    error_code: str | None
    error: str | None
    attempt: int
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class IngestTriggerResponse(BaseModel):
    job_id: UUID
    document_id: UUID
    status: str


class EmbedTriggerResponse(BaseModel):
    document_id: UUID
    status: str
