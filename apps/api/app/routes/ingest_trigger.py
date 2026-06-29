from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.ingest import IngestScheduleError, schedule_document_ingest

_STATUS_MAP = {
    "document_not_found": status.HTTP_404_NOT_FOUND,
    "document_already_indexing": status.HTTP_409_CONFLICT,
    "document_already_indexed": status.HTTP_409_CONFLICT,
    "ingest_job_already_active": status.HTTP_409_CONFLICT,
    "document_not_ingestible": status.HTTP_409_CONFLICT,
}


async def trigger_document_ingest(session: AsyncSession, document_id: UUID) -> tuple[UUID, str]:
    try:
        job_id = await schedule_document_ingest(session, document_id)
    except IngestScheduleError as exc:
        raise HTTPException(
            status_code=_STATUS_MAP.get(exc.code, status.HTTP_400_BAD_REQUEST),
            detail=exc.code,
        ) from exc
    return job_id, "queued"
