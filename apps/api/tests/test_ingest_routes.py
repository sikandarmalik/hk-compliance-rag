from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.models import Document, DocumentStatus, IngestJob, IngestJobStatus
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


def _sample_job(document: Document) -> IngestJob:
    now = datetime.now(UTC)
    return IngestJob(
        id=uuid4(),
        document_id=document.id,
        status=IngestJobStatus.QUEUED,
        attempt=1,
        created_at=now,
    )


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


async def test_trigger_ingest_returns_202(client):
    document = _sample_document()
    job = _sample_job(document)

    with patch(
        "app.routes.documents.trigger_document_ingest",
        new_callable=AsyncMock,
        return_value=(job.id, "queued"),
    ):
        response = await client.post(f"/v1/documents/{document.id}/ingest")

    assert response.status_code == 202
    body = response.json()
    assert body["job_id"] == str(job.id)
    assert body["document_id"] == str(document.id)


async def test_get_ingest_job_not_found(client):
    from app.routes.ingest import get_ingest_job_repository

    job_repo = AsyncMock()
    job_repo.get_by_id = AsyncMock(return_value=None)
    app.dependency_overrides[get_ingest_job_repository] = lambda: job_repo

    try:
        response = await client.get(f"/v1/ingest-jobs/{uuid4()}")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
