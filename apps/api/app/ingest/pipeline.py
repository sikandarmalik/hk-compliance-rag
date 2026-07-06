import json
import uuid
from datetime import UTC, datetime

import structlog
from azure.core.exceptions import AzureError
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.db.models import DocumentStatus
from app.db.repository import ChunkRepository, DocumentRepository, IngestJobRepository
from app.db.session import async_session_factory
from app.ingest.chunker import chunk_blocks
from app.ingest.errors import IngestError
from app.ingest.parser import parse_pdf
from app.queue.enqueue import enqueue_embed
from app.search.client import delete_chunks_for_document
from app.storage.blob import (
    build_processed_blob_key,
    download_bytes,
    parse_raw_blob_key,
    upload_text,
)

logger = structlog.get_logger()


async def run_ingest(*, document_id: uuid.UUID, job_id: uuid.UUID, attempt: int = 1) -> None:
    async with async_session_factory() as session:
        doc_repo = DocumentRepository(session)
        job_repo = IngestJobRepository(session)
        chunk_repo = ChunkRepository(session)

        document = await doc_repo.get_by_id(document_id)
        if document is None:
            await _fail_job(
                job_repo,
                job_id,
                stage="download",
                code="document_not_found",
                message=f"document {document_id} not found",
                attempt=attempt,
            )
            return

        await job_repo.mark_running(job_id, attempt=attempt)
        await doc_repo.update_status(document_id, DocumentStatus.INDEXING)

        try:
            _issuer_slug, doc_slug = parse_raw_blob_key(document.s3_key)
        except ValueError as exc:
            await _fail_job(
                job_repo,
                job_id,
                document_id=document_id,
                doc_repo=doc_repo,
                stage="download",
                code="pdf_corrupt",
                message=str(exc),
                attempt=attempt,
            )
            return

        try:
            pdf_bytes = download_bytes(key=document.s3_key)
        except AzureError as exc:
            code = "blob_timeout" if "timeout" in str(exc).lower() else "blob_unavailable"
            if attempt < settings.ingest_arq_max_tries:
                raise IngestError("download", code, str(exc), retryable=True) from exc
            await _fail_job(
                job_repo,
                job_id,
                document_id=document_id,
                doc_repo=doc_repo,
                stage="download",
                code=code,
                message=str(exc),
                attempt=attempt,
            )
            return

        try:
            blocks = parse_pdf(pdf_bytes)
        except IngestError as exc:
            await _fail_job(
                job_repo,
                job_id,
                document_id=document_id,
                doc_repo=doc_repo,
                stage=exc.stage,
                code=exc.code,
                message=exc.message,
                attempt=attempt,
            )
            return

        total_chars = sum(len(block.text) for block in blocks)
        if total_chars < settings.ingest_min_extract_chars:
            await _fail_job(
                job_repo,
                job_id,
                document_id=document_id,
                doc_repo=doc_repo,
                stage="parse",
                code="parse_low_quality",
                message=f"extracted only {total_chars} characters",
                attempt=attempt,
            )
            return

        try:
            drafts = chunk_blocks(
                blocks,
                issuer=document.issuer,
                document_title=document.title,
                source_doc_id=doc_slug,
            )
            if not drafts:
                raise IngestError("chunk", "empty_extract", "chunker produced no chunks", retryable=False)
        except IngestError as exc:
            await _fail_job(
                job_repo,
                job_id,
                document_id=document_id,
                doc_repo=doc_repo,
                stage=exc.stage,
                code=exc.code,
                message=exc.message,
                attempt=attempt,
            )
            return

        chunks_payload = [
            {
                "chunk_index": draft.chunk_index,
                "content": draft.content,
                "metadata_json": draft.metadata_json,
            }
            for draft in drafts
        ]
        parse_meta = {
            "document_id": str(document_id),
            "block_count": len(blocks),
            "chunk_count": len(drafts),
            "total_chars": total_chars,
            "ingested_at": datetime.now(UTC).isoformat(),
        }

        try:
            delete_chunks_for_document(str(document_id))
            await chunk_repo.delete_for_document(document_id)
            await chunk_repo.bulk_create(document_id=document_id, drafts=drafts)

            upload_text(
                key=build_processed_blob_key(document.issuer, doc_slug, "chunks.json"),
                text=json.dumps(chunks_payload, ensure_ascii=False),
            )
            upload_text(
                key=build_processed_blob_key(document.issuer, doc_slug, "parse_meta.json"),
                text=json.dumps(parse_meta, ensure_ascii=False),
            )
        except AzureError as exc:
            code = "blob_timeout" if "timeout" in str(exc).lower() else "blob_unavailable"
            if attempt < settings.ingest_arq_max_tries:
                raise IngestError("persist", code, str(exc), retryable=True) from exc
            await _fail_job(
                job_repo,
                job_id,
                document_id=document_id,
                doc_repo=doc_repo,
                stage="persist",
                code=code,
                message=str(exc),
                attempt=attempt,
            )
            return
        except SQLAlchemyError as exc:
            if attempt < settings.ingest_arq_max_tries:
                raise IngestError("persist", "db_transient", str(exc), retryable=True) from exc
            await _fail_job(
                job_repo,
                job_id,
                document_id=document_id,
                doc_repo=doc_repo,
                stage="persist",
                code="db_transient",
                message=str(exc),
                attempt=attempt,
            )
            return

        await job_repo.mark_completed(job_id)
        await doc_repo.update_status(document_id, DocumentStatus.INDEXED)
        logger.info(
            "ingest_completed",
            document_id=str(document_id),
            job_id=str(job_id),
            chunks=len(drafts),
        )

        if settings.embed_auto_enqueue:
            if settings.azure_openai_configured and settings.azure_search_configured:
                await enqueue_embed(document_id=document_id)
                logger.info("embed_queued", document_id=str(document_id))
            else:
                logger.warning("embed_skipped_azure_not_configured", document_id=str(document_id))


async def _fail_job(
    job_repo: IngestJobRepository,
    job_id: uuid.UUID,
    *,
    stage: str,
    code: str,
    message: str,
    attempt: int,
    document_id: uuid.UUID | None = None,
    doc_repo: DocumentRepository | None = None,
) -> None:
    await job_repo.mark_failed(
        job_id,
        failure_stage=stage,
        error_code=code,
        error=message,
        attempt=attempt,
    )
    if document_id is not None and doc_repo is not None:
        await doc_repo.update_status(document_id, DocumentStatus.FAILED)
    logger.warning(
        "ingest_failed",
        job_id=str(job_id),
        document_id=str(document_id) if document_id else None,
        stage=stage,
        code=code,
    )
