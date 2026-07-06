from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.chat.errors import ChatError
from app.main import app
from app.schemas.chat import ChatResponse, Citation


@pytest.fixture
def client():
    from app.db.session import get_db

    async def _override_db():
        session = MagicMock()
        yield session

    app.dependency_overrides[get_db] = _override_db
    transport = ASGITransport(app=app)
    yield AsyncClient(transport=transport, base_url="http://test")
    app.dependency_overrides.clear()


async def test_chat_returns_answer(client):
    citation = Citation(
        chunk_id=uuid4(),
        document_id=uuid4(),
        chunk_index=0,
        issuer="HKMA",
        document_title="AML Guideline",
        source_doc_id="hkma-aml-guideline",
        page_start=1,
        page_end=1,
        section="Customer due diligence",
        score=0.91,
    )
    response_payload = ChatResponse(
        answer="Maintain effective AML controls [1].",
        citations=[citation],
        retrieved_chunk_count=1,
        prompt_version="rag-basic-v1",
        outcome="answered",
    )

    with patch(
        "app.routes.chat.answer_question",
        new_callable=AsyncMock,
        return_value=response_payload,
    ):
        response = await client.post(
            "/v1/chat",
            json={"question": "What AML controls are required?"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Maintain effective AML controls [1]."
    assert body["citations"][0]["issuer"] == "HKMA"
    assert body["outcome"] == "answered"


async def test_chat_maps_missing_api_key_to_503(client):
    with patch(
        "app.routes.chat.answer_question",
        new_callable=AsyncMock,
        side_effect=ChatError("chat_api_key_missing", "missing key"),
    ):
        response = await client.post(
            "/v1/chat",
            json={"question": "What AML controls are required?"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == "chat_api_key_missing"


async def test_chat_applies_persona_and_allowed_issuers_headers(client):
    with patch("app.routes.chat.answer_question", new_callable=AsyncMock) as answer_question:
        answer_question.return_value = ChatResponse(
            answer="HKMA guidance says maintain controls [1].",
            citations=[],
            retrieved_chunk_count=0,
            prompt_version="rag-azure-compliance-v1",
            outcome="answered",
        )
        response = await client.post(
            "/v1/chat",
            headers={
                "X-Persona": "compliance",
                "X-Allowed-Issuers": "HKMA,SFC",
            },
            json={"question": "What controls are required?"},
        )

    assert response.status_code == 200
    request = answer_question.await_args.kwargs["request"]
    assert request.persona == "compliance"
    assert request.allowed_issuers == ["HKMA", "SFC"]
