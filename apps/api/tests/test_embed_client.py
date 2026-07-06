from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.embeddings.client import embed_texts
from app.ingest.errors import IngestError


@pytest.fixture
def mock_settings():
    with patch("app.embeddings.client.settings") as settings:
        settings.azure_openai_configured = True
        settings.azure_openai_endpoint = "https://example.openai.azure.com"
        settings.azure_openai_api_key = "test-key"
        settings.azure_openai_api_version = "2024-10-21"
        settings.azure_openai_embedding_deployment = "text-embedding-3-small"
        settings.embedding_dimensions = 3
        yield settings


async def test_embed_texts_returns_vectors(mock_settings):
    embedding_data = [
        MagicMock(index=1, embedding=[0.1, 0.2, 0.3]),
        MagicMock(index=0, embedding=[0.4, 0.5, 0.6]),
    ]
    response = MagicMock(data=embedding_data)
    mock_client = AsyncMock()
    mock_client.embeddings.create = AsyncMock(return_value=response)

    with patch("app.embeddings.client._client", return_value=mock_client):
        vectors = await embed_texts(["first", "second"])

    assert vectors == [[0.4, 0.5, 0.6], [0.1, 0.2, 0.3]]


async def test_embed_texts_missing_api_key():
    with patch("app.embeddings.client.settings") as settings:
        settings.azure_openai_configured = False
        with pytest.raises(IngestError) as exc_info:
            await embed_texts(["hello"])
    assert exc_info.value.code == "embed_api_key_missing"


async def test_embed_texts_dimension_mismatch(mock_settings):
    response = MagicMock(data=[MagicMock(index=0, embedding=[0.1, 0.2])])
    mock_client = AsyncMock()
    mock_client.embeddings.create = AsyncMock(return_value=response)

    with patch("app.embeddings.client._client", return_value=mock_client):
        with pytest.raises(IngestError) as exc_info:
            await embed_texts(["hello"])
    assert exc_info.value.code == "embed_dimension_mismatch"
