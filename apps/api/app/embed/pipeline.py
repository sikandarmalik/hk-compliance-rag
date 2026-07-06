import uuid
from dataclasses import dataclass

import structlog
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.db.repository import ChunkRepository, DocumentRepository
from app.db.session import async_session_factory
from app.embeddings.client import embed_texts
from app.ingest.errors import IngestError
from app.search.client import (
    chunk_to_search_document,
    delete_chunk_documents,
    index_chunk_documents,
    list_indexed_chunk_ids_for_document,
)

logger = structlog.get_logger()


@dataclass(frozen=True)
class SearchReconciliationReport:
    document_id: uuid.UUID
    postgres_chunk_ids: list[str]
    search_chunk_ids: list[str]
    missing_in_search: list[str]
    stale_in_search: list[str]
    repaired: bool = False

    @property
    def in_sync(self) -> bool:
        return not self.missing_in_search and not self.stale_in_search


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

        chunks = await chunk_repo.list_missing_search_index(document_id)
        if not chunks:
            logger.info(
                "embed_skipped",
                document_id=str(document_id),
                reason="no_chunks_or_already_indexed",
            )
            return 0

        indexed = 0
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
                    indexed_so_far=indexed,
                )
                raise

            documents = [
                chunk_to_search_document(chunk, vector)
                for chunk, vector in zip(batch, vectors, strict=True)
            ]
            try:
                index_chunk_documents(documents)
                await chunk_repo.mark_search_indexed_batch([chunk.id for chunk in batch])
                indexed += len(batch)
            except SQLAlchemyError as exc:
                if attempt < settings.ingest_arq_max_tries:
                    raise IngestError("embed", "db_transient", str(exc), retryable=True) from exc
                raise IngestError("embed", "db_transient", str(exc), retryable=False) from exc
            except Exception as exc:  # noqa: BLE001
                if attempt < settings.ingest_arq_max_tries:
                    raise IngestError("embed", "search_transient", str(exc), retryable=True) from exc
                raise IngestError("embed", "search_transient", str(exc), retryable=False) from exc

        logger.info(
            "embed_completed",
            document_id=str(document_id),
            chunks=indexed,
        )
        return indexed


async def reconcile_document_search_index(
    *,
    document_id: uuid.UUID,
    repair: bool = False,
    attempt: int = 1,
) -> SearchReconciliationReport:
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

        chunks = await chunk_repo.list_for_document(document_id)
        postgres_chunk_ids = {str(chunk.id) for chunk in chunks}
        search_chunk_ids = list_indexed_chunk_ids_for_document(str(document_id))

        missing_in_search = sorted(postgres_chunk_ids - search_chunk_ids)
        stale_in_search = sorted(search_chunk_ids - postgres_chunk_ids)

        if repair:
            if stale_in_search:
                delete_chunk_documents(stale_in_search)
            if missing_in_search:
                await chunk_repo.mark_search_unindexed_batch(
                    [uuid.UUID(chunk_id) for chunk_id in missing_in_search]
                )

    if repair and missing_in_search:
        await run_embed(document_id=document_id, attempt=attempt)

    report = SearchReconciliationReport(
        document_id=document_id,
        postgres_chunk_ids=sorted(postgres_chunk_ids),
        search_chunk_ids=sorted(search_chunk_ids),
        missing_in_search=missing_in_search,
        stale_in_search=stale_in_search,
        repaired=repair,
    )
    logger.info(
        "search_reconciliation_completed",
        document_id=str(document_id),
        missing_in_search=len(missing_in_search),
        stale_in_search=len(stale_in_search),
        repaired=repair,
    )
    return report
