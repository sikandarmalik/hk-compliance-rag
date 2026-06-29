from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DocumentStatus
from app.db.repository import DocumentRepository, IngestJobRepository
from app.queue.enqueue import enqueue_ingest


class IngestScheduleError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


async def schedule_document_ingest(session: AsyncSession, document_id: uuid.UUID) -> uuid.UUID:
    doc_repo = DocumentRepository(session)
    job_repo = IngestJobRepository(session)

    document = await doc_repo.get_by_id(document_id)
    if document is None:
        raise IngestScheduleError("document_not_found")

    if document.status == DocumentStatus.INDEXING:
        raise IngestScheduleError("document_already_indexing")

    if document.status == DocumentStatus.INDEXED:
        raise IngestScheduleError("document_already_indexed")

    active = await job_repo.get_active_for_document(document_id)
    if active is not None:
        raise IngestScheduleError("ingest_job_already_active")

    if document.status not in (DocumentStatus.PENDING, DocumentStatus.FAILED):
        raise IngestScheduleError("document_not_ingestible")

    job = await job_repo.create(document_id=document_id)
    await enqueue_ingest(document_id=document_id, job_id=job.id)
    return job.id
