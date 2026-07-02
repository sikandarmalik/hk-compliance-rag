from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch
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
        status=DocumentStatus.INDEXED,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


async def test_trigger_embed_returns_202(client):
    document = _sample_document()

    with patch(
        "app.routes.documents.trigger_document_embed",
        new_callable=AsyncMock,
        return_value="queued",
    ):
        response = await client.post(f"/v1/documents/{document.id}/embed")

    assert response.status_code == 202
    body = response.json()
    assert body["document_id"] == str(document.id)
    assert body["status"] == "queued"
