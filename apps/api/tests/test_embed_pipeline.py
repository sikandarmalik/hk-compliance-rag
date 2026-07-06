"""Tests for embed pipeline."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.db.models import Chunk, Document, DocumentStatus
from app.embed.pipeline import reconcile_document_search_index, run_embed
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
        metadata_json={},
        search_indexed_at=None,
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
        patch("app.embed.pipeline.index_chunk_documents") as index_chunk_documents,
    ):
        factory.return_value = session
        yield {
            "doc_repo": doc_repo,
            "chunk_repo": chunk_repo,
            "embed_texts": embed_texts,
            "index_chunk_documents": index_chunk_documents,
        }


async def test_run_embed_indexes_chunks(mock_session_factory):
    document = _document()
    chunks = [_chunk(document.id, 0), _chunk(document.id, 1)]
    mock_session_factory["doc_repo"].get_by_id = AsyncMock(return_value=document)
    mock_session_factory["chunk_repo"].list_missing_search_index = AsyncMock(return_value=chunks)
    mock_session_factory["embed_texts"].return_value = [[0.1] * 1536, [0.2] * 1536]

    with patch("app.embed.pipeline.settings") as settings:
        settings.embed_batch_size = 64
        settings.ingest_arq_max_tries = 3
        count = await run_embed(document_id=document.id)

    assert count == 2
    mock_session_factory["index_chunk_documents"].assert_called_once()
    mock_session_factory["chunk_repo"].mark_search_indexed_batch.assert_awaited_once()


async def test_run_embed_skips_when_no_chunks(mock_session_factory):
    document = _document()
    mock_session_factory["doc_repo"].get_by_id = AsyncMock(return_value=document)
    mock_session_factory["chunk_repo"].list_missing_search_index = AsyncMock(return_value=[])

    count = await run_embed(document_id=document.id)
    assert count == 0
    mock_session_factory["embed_texts"].assert_not_called()


async def test_run_embed_document_not_found(mock_session_factory):
    mock_session_factory["doc_repo"].get_by_id = AsyncMock(return_value=None)

    with pytest.raises(IngestError) as exc_info:
        await run_embed(document_id=uuid4())
    assert exc_info.value.code == "document_not_found"


async def test_reconcile_document_search_index_reports_drift(mock_session_factory):
    document = _document()
    chunk = _chunk(document.id, 0)
    stale_chunk_id = str(uuid4())
    mock_session_factory["doc_repo"].get_by_id = AsyncMock(return_value=document)
    mock_session_factory["chunk_repo"].list_for_document = AsyncMock(return_value=[chunk])

    with (
        patch(
            "app.embed.pipeline.list_indexed_chunk_ids_for_document",
            return_value={stale_chunk_id},
        ),
        patch("app.embed.pipeline.delete_chunk_documents") as delete_chunk_documents,
    ):
        report = await reconcile_document_search_index(document_id=document.id)

    assert report.in_sync is False
    assert report.missing_in_search == [str(chunk.id)]
    assert report.stale_in_search == [stale_chunk_id]
    assert report.repaired is False
    delete_chunk_documents.assert_not_called()


async def test_reconcile_document_search_index_repairs_drift(mock_session_factory):
    document = _document()
    chunk = _chunk(document.id, 0)
    stale_chunk_id = str(uuid4())
    mock_session_factory["doc_repo"].get_by_id = AsyncMock(return_value=document)
    mock_session_factory["chunk_repo"].list_for_document = AsyncMock(return_value=[chunk])
    mock_session_factory["chunk_repo"].mark_search_unindexed_batch = AsyncMock()

    with (
        patch(
            "app.embed.pipeline.list_indexed_chunk_ids_for_document",
            return_value={stale_chunk_id},
        ),
        patch("app.embed.pipeline.delete_chunk_documents") as delete_chunk_documents,
        patch("app.embed.pipeline.run_embed", new_callable=AsyncMock) as run_embed_mock,
    ):
        report = await reconcile_document_search_index(document_id=document.id, repair=True)

    assert report.repaired is True
    delete_chunk_documents.assert_called_once_with([stale_chunk_id])
    mock_session_factory["chunk_repo"].mark_search_unindexed_batch.assert_awaited_once_with(
        [chunk.id]
    )
    run_embed_mock.assert_awaited_once_with(document_id=document.id, attempt=1)
