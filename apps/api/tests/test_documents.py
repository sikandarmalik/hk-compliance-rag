from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.models import Document, DocumentStatus
from app.main import app


def _sample_document() -> Document:
    now = datetime.now(UTC)
    return Document(
        id=uuid4(),
        s3_key="raw/hkma/sample-doc/source.pdf",
        issuer="HKMA",
        title="Sample",
        language="en",
        checksum="abc",
        status=DocumentStatus.PENDING,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def mock_repo():
    repo = MagicMock()
    repo.list_documents = AsyncMock(return_value=([], 0))
    repo.get_by_id = AsyncMock(return_value=None)
    repo.get_by_s3_key = AsyncMock(return_value=None)
    repo.create = AsyncMock()
    return repo


@pytest.fixture
def client(mock_repo):
    from app.db.session import get_db
    from app.routes.documents import get_document_repository

    async def _override_db():
        session = MagicMock()
        yield session

    app.dependency_overrides[get_document_repository] = lambda: mock_repo
    app.dependency_overrides[get_db] = _override_db
    transport = ASGITransport(app=app)
    yield AsyncClient(transport=transport, base_url="http://test")
    app.dependency_overrides.clear()


async def test_list_documents_empty(client, mock_repo):
    response = await client.get("/v1/documents")
    assert response.status_code == 200
    body = response.json()
    assert body["items"] == []
    assert body["total"] == 0


async def test_get_document_not_found(client, mock_repo):
    response = await client.get(f"/v1/documents/{uuid4()}")
    assert response.status_code == 404


async def test_preview_url_for_document(client, mock_repo):
    document = _sample_document()
    mock_repo.get_by_id.return_value = document

    with patch("app.routes.documents.generate_presigned_get_url", return_value="http://localhost:9000/preview"):
        response = await client.get(f"/v1/documents/{document.id}/preview-url")

    assert response.status_code == 200
    body = response.json()
    assert body["url"] == "http://localhost:9000/preview"
    assert body["document_id"] == str(document.id)


async def test_upload_document(client, mock_repo):
    document = _sample_document()
    mock_repo.create.return_value = document

    with (
        patch("app.routes.documents.upload_bytes") as upload_mock,
        patch("app.routes.documents.trigger_document_ingest", new_callable=AsyncMock) as ingest_mock,
    ):
        response = await client.post(
            "/v1/documents/upload",
            data={
                "doc_id": "sample-doc",
                "issuer": "HKMA",
                "title": "Sample",
                "language": "en",
            },
            files={"file": ("source.pdf", b"%PDF-1.4\n", "application/pdf")},
        )

    assert response.status_code == 201
    upload_mock.assert_called_once()
    mock_repo.create.assert_awaited_once()
    ingest_mock.assert_awaited_once()
