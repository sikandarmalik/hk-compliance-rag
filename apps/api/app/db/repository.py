import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk, Document, DocumentStatus, IngestJob, IngestJobStatus
from app.ingest.chunker import ChunkDraft


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        s3_key: str,
        issuer: str,
        title: str,
        language: str,
        checksum: str,
        doc_id: uuid.UUID | None = None,
    ) -> Document:
        document = Document(
            id=doc_id or uuid.uuid4(),
            s3_key=s3_key,
            issuer=issuer.upper(),
            title=title,
            language=language,
            checksum=checksum,
            status=DocumentStatus.PENDING,
        )
        self.session.add(document)
        await self.session.commit()
        await self.session.refresh(document)
        return document

    async def get_by_id(self, document_id: uuid.UUID) -> Document | None:
        result = await self.session.execute(select(Document).where(Document.id == document_id))
        return result.scalar_one_or_none()

    async def get_by_s3_key(self, s3_key: str) -> Document | None:
        result = await self.session.execute(select(Document).where(Document.s3_key == s3_key))
        return result.scalar_one_or_none()

    async def list_documents(
        self,
        *,
        issuer: str | None = None,
        status: DocumentStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Document], int]:
        query = select(Document)
        count_query = select(func.count()).select_from(Document)

        if issuer:
            issuer_upper = issuer.upper()
            query = query.where(Document.issuer == issuer_upper)
            count_query = count_query.where(Document.issuer == issuer_upper)
        if status is not None:
            query = query.where(Document.status == status)
            count_query = count_query.where(Document.status == status)

        query = query.order_by(Document.created_at.desc()).limit(limit).offset(offset)

        items_result = await self.session.execute(query)
        count_result = await self.session.execute(count_query)

        return list(items_result.scalars().all()), int(count_result.scalar_one())

    async def update_status(self, document_id: uuid.UUID, status: DocumentStatus) -> None:
        document = await self.get_by_id(document_id)
        if document is None:
            return
        document.status = status
        document.updated_at = datetime.now(UTC)
        await self.session.commit()


class IngestJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, *, document_id: uuid.UUID) -> IngestJob:
        job = IngestJob(
            document_id=document_id,
            status=IngestJobStatus.QUEUED,
            attempt=1,
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        return job

    async def get_by_id(self, job_id: uuid.UUID) -> IngestJob | None:
        result = await self.session.execute(select(IngestJob).where(IngestJob.id == job_id))
        return result.scalar_one_or_none()

    async def get_active_for_document(self, document_id: uuid.UUID) -> IngestJob | None:
        result = await self.session.execute(
            select(IngestJob)
            .where(IngestJob.document_id == document_id)
            .where(IngestJob.status.in_([IngestJobStatus.QUEUED, IngestJobStatus.RUNNING]))
            .order_by(IngestJob.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def mark_running(self, job_id: uuid.UUID, *, attempt: int) -> None:
        job = await self.get_by_id(job_id)
        if job is None:
            return
        job.status = IngestJobStatus.RUNNING
        job.attempt = attempt
        job.started_at = datetime.now(UTC)
        await self.session.commit()

    async def mark_completed(self, job_id: uuid.UUID) -> None:
        job = await self.get_by_id(job_id)
        if job is None:
            return
        job.status = IngestJobStatus.COMPLETED
        job.completed_at = datetime.now(UTC)
        job.failure_stage = None
        job.error_code = None
        job.error = None
        await self.session.commit()

    async def mark_failed(
        self,
        job_id: uuid.UUID,
        *,
        failure_stage: str,
        error_code: str,
        error: str,
        attempt: int,
    ) -> None:
        job = await self.get_by_id(job_id)
        if job is None:
            return
        job.status = IngestJobStatus.FAILED
        job.failure_stage = failure_stage
        job.error_code = error_code
        job.error = error
        job.attempt = attempt
        job.completed_at = datetime.now(UTC)
        await self.session.commit()


class ChunkRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def delete_for_document(self, document_id: uuid.UUID) -> None:
        await self.session.execute(delete(Chunk).where(Chunk.document_id == document_id))
        await self.session.commit()

    async def bulk_create(self, *, document_id: uuid.UUID, drafts: list[ChunkDraft]) -> int:
        for draft in drafts:
            self.session.add(
                Chunk(
                    document_id=document_id,
                    chunk_index=draft.chunk_index,
                    content=draft.content,
                    metadata_json=draft.metadata_json,
                    embedding=None,
                )
            )
        await self.session.commit()
        return len(drafts)

    async def count_for_document(self, document_id: uuid.UUID) -> int:
        result = await self.session.execute(
            select(Chunk).where(Chunk.document_id == document_id)
        )
        return len(result.scalars().all())

    async def list_missing_embeddings(self, document_id: uuid.UUID) -> list[Chunk]:
        result = await self.session.execute(
            select(Chunk)
            .where(Chunk.document_id == document_id, Chunk.embedding.is_(None))
            .order_by(Chunk.chunk_index)
        )
        return list(result.scalars().all())

    async def update_embeddings_batch(
        self,
        pairs: list[tuple[uuid.UUID, list[float]]],
    ) -> None:
        for chunk_id, vector in pairs:
            chunk = await self.session.get(Chunk, chunk_id)
            if chunk is not None:
                chunk.embedding = vector
        await self.session.commit()
