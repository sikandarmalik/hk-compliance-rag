from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import DocumentStatus
from app.db.repository import ChunkRepository, DocumentRepository
from app.queue.enqueue import enqueue_embed


class EmbedScheduleError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


async def schedule_document_embed(session: AsyncSession, document_id: uuid.UUID) -> None:
    if not settings.azure_openai_configured:
        raise EmbedScheduleError("embed_api_key_missing")
    if not settings.azure_search_configured:
        raise EmbedScheduleError("search_not_configured")

    doc_repo = DocumentRepository(session)
    chunk_repo = ChunkRepository(session)

    document = await doc_repo.get_by_id(document_id)
    if document is None:
        raise EmbedScheduleError("document_not_found")

    if document.status != DocumentStatus.INDEXED:
        raise EmbedScheduleError("document_not_embeddible")

    missing = await chunk_repo.list_missing_search_index(document_id)
    if not missing:
        raise EmbedScheduleError("document_already_embedded")

    await enqueue_embed(document_id=document_id)
