import uuid

import structlog
from arq.worker import Retry

from app.config import settings
from app.ingest.errors import IngestError
from app.ingest.pipeline import run_ingest

logger = structlog.get_logger()


async def ingest_document(ctx: dict, document_id: str, job_id: str) -> None:
    attempt = int(ctx.get("job_try", 1))
    logger.info(
        "ingest_job_started",
        document_id=document_id,
        job_id=job_id,
        attempt=attempt,
    )
    try:
        await run_ingest(
            document_id=uuid.UUID(document_id),
            job_id=uuid.UUID(job_id),
            attempt=attempt,
        )
    except IngestError as exc:
        if exc.retryable and attempt < settings.ingest_arq_max_tries:
            raise Retry(defer=attempt * 5) from exc
        logger.warning(
            "ingest_job_exhausted_retries",
            document_id=document_id,
            job_id=job_id,
            code=exc.code,
        )
