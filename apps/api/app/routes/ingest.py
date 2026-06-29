from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repository import IngestJobRepository
from app.db.session import get_db
from app.schemas.ingest import IngestJobResponse

router = APIRouter(prefix="/v1/ingest-jobs", tags=["ingest"])


def get_ingest_job_repository(session: AsyncSession = Depends(get_db)) -> IngestJobRepository:
    return IngestJobRepository(session)


@router.get("/{job_id}", response_model=IngestJobResponse)
async def get_ingest_job(
    job_id: UUID,
    repo: IngestJobRepository = Depends(get_ingest_job_repository),
) -> IngestJobResponse:
    job = await repo.get_by_id(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ingest_job_not_found")
    return IngestJobResponse.model_validate(job)
