import uuid

import structlog
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.db.repository import ChunkRepository, DocumentRepository
from app.db.session import async_session_factory
from app.embeddings.client import embed_texts
from app.ingest.errors import IngestError

logger = structlog.get_logger()


async def run_embed(*, document_id: uuid.UUID, attempt: int = 1) -> int:
    async with async_session_factory() as session:
        doc_repo = DocumentRepository(session)
        chunk_repo = ChunkRepository(session)

        document = await doc_repo.get_by_id(document_id)
        if document is None:
            raise IngestError(
                "embed",
                "document_not_found",
                f"document {document_id} not found",
                retryable=False,
            )

        chunks = await chunk_repo.list_missing_embeddings(document_id)
        if not chunks:
            logger.info("embed_skipped", document_id=str(document_id), reason="no_chunks_or_already_embedded")
            return 0

        embedded = 0
        batch_size = settings.embed_batch_size

        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            texts = [chunk.content for chunk in batch]
            try:
                vectors = await embed_texts(texts)
            except IngestError as exc:
                if exc.retryable and attempt < settings.ingest_arq_max_tries:
                    raise
                logger.warning(
                    "embed_failed",
                    document_id=str(document_id),
                    code=exc.code,
                    embedded_so_far=embedded,
                )
                raise

            try:
                pairs = [(chunk.id, vector) for chunk, vector in zip(batch, vectors, strict=True)]
                await chunk_repo.update_embeddings_batch(pairs)
                embedded += len(pairs)
            except SQLAlchemyError as exc:
                if attempt < settings.ingest_arq_max_tries:
                    raise IngestError("embed", "db_transient", str(exc), retryable=True) from exc
                raise IngestError("embed", "db_transient", str(exc), retryable=False) from exc

        logger.info(
            "embed_completed",
            document_id=str(document_id),
            chunks=embedded,
        )
        return embedded
