import uuid

import structlog
from arq.worker import Retry

from app.config import settings
from app.embed.pipeline import run_embed
from app.ingest.errors import IngestError

logger = structlog.get_logger()


async def embed_document(ctx: dict, document_id: str) -> None:
    attempt = int(ctx.get("job_try", 1))
    logger.info("embed_job_started", document_id=document_id, attempt=attempt)
    try:
        count = await run_embed(document_id=uuid.UUID(document_id), attempt=attempt)
        logger.info("embed_job_finished", document_id=document_id, chunks=count)
    except IngestError as exc:
        if exc.retryable and attempt < settings.ingest_arq_max_tries:
            raise Retry(defer=attempt * 5) from exc
        logger.warning(
            "embed_job_exhausted_retries",
            document_id=document_id,
            code=exc.code,
        )
