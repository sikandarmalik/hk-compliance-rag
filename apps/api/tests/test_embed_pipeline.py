"""Tests for embed pipeline."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.db.models import Chunk, Document, DocumentStatus
from app.embed.pipeline import run_embed
from app.ingest.errors import IngestError


def _document() -> Document:
    now = datetime.now(UTC)
    return Document(
        id=uuid4(),
        s3_key="raw/hkma/sample/source.pdf",
        issuer="HKMA",
        title="Sample",
        language="en",
        checksum="abc",
        status=DocumentStatus.INDEXED,
        created_at=now,
        updated_at=now,
    )


def _chunk(document_id, index: int) -> Chunk:
    return Chunk(
        id=uuid4(),
        document_id=document_id,
        chunk_index=index,
        content=f"chunk {index}",
        embedding=None,
        metadata_json={},
        created_at=datetime.now(UTC),
    )


@pytest.fixture
def mock_session_factory():
    session = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)

    doc_repo = AsyncMock()
    chunk_repo = AsyncMock()

    with (
        patch("app.embed.pipeline.async_session_factory") as factory,
        patch("app.embed.pipeline.DocumentRepository", return_value=doc_repo),
        patch("app.embed.pipeline.ChunkRepository", return_value=chunk_repo),
        patch("app.embed.pipeline.embed_texts", new_callable=AsyncMock) as embed_texts,
    ):
        factory.return_value = session
        yield {
            "doc_repo": doc_repo,
            "chunk_repo": chunk_repo,
            "embed_texts": embed_texts,
        }


async def test_run_embed_updates_chunks(mock_session_factory):
    document = _document()
    chunks = [_chunk(document.id, 0), _chunk(document.id, 1)]
    mock_session_factory["doc_repo"].get_by_id = AsyncMock(return_value=document)
    mock_session_factory["chunk_repo"].list_missing_embeddings = AsyncMock(return_value=chunks)
    mock_session_factory["embed_texts"].return_value = [[0.1] * 1536, [0.2] * 1536]

    with patch("app.embed.pipeline.settings") as settings:
        settings.embed_batch_size = 64
        settings.ingest_arq_max_tries = 3
        count = await run_embed(document_id=document.id)

    assert count == 2
    mock_session_factory["chunk_repo"].update_embeddings_batch.assert_awaited_once()


async def test_run_embed_skips_when_no_chunks(mock_session_factory):
    document = _document()
    mock_session_factory["doc_repo"].get_by_id = AsyncMock(return_value=document)
    mock_session_factory["chunk_repo"].list_missing_embeddings = AsyncMock(return_value=[])

    count = await run_embed(document_id=document.id)
    assert count == 0
    mock_session_factory["embed_texts"].assert_not_called()


async def test_run_embed_document_not_found(mock_session_factory):
    mock_session_factory["doc_repo"].get_by_id = AsyncMock(return_value=None)

    with pytest.raises(IngestError) as exc_info:
        await run_embed(document_id=uuid4())
    assert exc_info.value.code == "document_not_found"
