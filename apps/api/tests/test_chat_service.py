from unittest.mock import AsyncMock, patch
from uuid import uuid4

from app.chat.service import answer_question
from app.chat.types import RetrievedChunk
from app.schemas.chat import ChatRequest


def _retrieved_chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid4(),
        document_id=uuid4(),
        chunk_index=0,
        content="Authorized institutions should maintain effective AML controls.",
        metadata={
            "issuer": "HKMA",
            "document_title": "AML Guideline",
            "source_doc_id": "hkma-aml-guideline",
            "page_start": 12,
            "page_end": 12,
            "section": "Customer due diligence",
        },
        reranker_score=2.4,
    )


async def test_answer_question_returns_answer_with_citations():
    session = AsyncMock()
    chunk = _retrieved_chunk()
    audit_repo = AsyncMock()

    with (
        patch("app.chat.service.settings") as settings,
        patch("app.chat.service.analyze_text_safety", new_callable=AsyncMock, return_value=(True, None)),
        patch("app.chat.service.embed_texts", new_callable=AsyncMock) as embed_texts,
        patch("app.chat.service.hybrid_search", return_value=[chunk]) as hybrid_search,
        patch("app.chat.service.generate_answer", new_callable=AsyncMock) as generate_answer,
        patch("app.chat.service.AuditLogRepository", return_value=audit_repo),
    ):
        settings.azure_search_configured = True
        settings.chat_abstain_on_content_safety = True
        settings.chat_abstain_min_reranker_score = 1.5
        embed_texts.return_value = [[0.1] * 1536]
        generate_answer.return_value = "AIs should maintain AML controls [1]."

        response = await answer_question(
            session=session,
            request=ChatRequest(question="What AML controls are required?", allowed_issuers=["HKMA"]),
        )

    assert response.answer == "AIs should maintain AML controls [1]."
    assert response.retrieved_chunk_count == 1
    assert response.citations[0].issuer == "HKMA"
    assert response.outcome == "answered"
    assert response.abstain_reason is None
    hybrid_search.assert_called_once()
    assert hybrid_search.call_args.kwargs["allowed_issuers"] == ["HKMA"]
    audit_repo.create.assert_awaited_once()
    audit_kwargs = audit_repo.create.await_args.kwargs
    assert audit_kwargs["outcome"] == "answered"
    assert audit_kwargs["retrieval_metadata"]["retrieved_count"] == 1
    assert audit_kwargs["retrieval_metadata"]["qualified_count"] == 1


async def test_answer_question_abstains_when_no_chunks():
    session = AsyncMock()
    audit_repo = AsyncMock()

    with (
        patch("app.chat.service.settings") as settings,
        patch("app.chat.service.analyze_text_safety", new_callable=AsyncMock, return_value=(True, None)),
        patch("app.chat.service.embed_texts", new_callable=AsyncMock) as embed_texts,
        patch("app.chat.service.hybrid_search", return_value=[]),
        patch("app.chat.service.generate_answer", new_callable=AsyncMock) as generate_answer,
        patch("app.chat.service.AuditLogRepository", return_value=audit_repo),
    ):
        settings.azure_search_configured = True
        settings.chat_abstain_on_content_safety = True
        embed_texts.return_value = [[0.1] * 1536]

        response = await answer_question(
            session=session,
            request=ChatRequest(question="What does the corpus say about topic X?"),
        )

    assert "do not have enough indexed source material" in response.answer
    assert response.citations == []
    assert response.outcome == "abstained"
    assert response.abstain_reason == "no_retrieval_results"
    generate_answer.assert_not_called()
    audit_repo.create.assert_awaited_once()
    assert audit_repo.create.await_args.kwargs["abstain_reason"] == "no_retrieval_results"


async def test_answer_question_abstains_when_reranker_score_is_low():
    session = AsyncMock()
    chunk = _retrieved_chunk()
    chunk = RetrievedChunk(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        chunk_index=chunk.chunk_index,
        content=chunk.content,
        metadata=chunk.metadata,
        reranker_score=0.4,
    )
    audit_repo = AsyncMock()

    with (
        patch("app.chat.service.settings") as settings,
        patch("app.chat.service.analyze_text_safety", new_callable=AsyncMock, return_value=(True, None)),
        patch("app.chat.service.embed_texts", new_callable=AsyncMock) as embed_texts,
        patch("app.chat.service.hybrid_search", return_value=[chunk]),
        patch("app.chat.service.generate_answer", new_callable=AsyncMock) as generate_answer,
        patch("app.chat.service.AuditLogRepository", return_value=audit_repo),
    ):
        settings.azure_search_configured = True
        settings.chat_abstain_on_content_safety = True
        settings.chat_abstain_min_reranker_score = 1.5
        embed_texts.return_value = [[0.1] * 1536]

        response = await answer_question(
            session=session,
            request=ChatRequest(question="What AML controls are required?"),
        )

    assert response.outcome == "abstained"
    assert response.abstain_reason == "low_relevance"
    assert response.citations == []
    generate_answer.assert_not_called()
    audit_kwargs = audit_repo.create.await_args.kwargs
    assert audit_kwargs["retrieval_metadata"]["retrieved_count"] == 1
    assert audit_kwargs["retrieval_metadata"]["qualified_count"] == 0


async def test_answer_question_blocks_unsafe_input_before_retrieval():
    session = AsyncMock()
    audit_repo = AsyncMock()

    with (
        patch("app.chat.service.settings") as settings,
        patch(
            "app.chat.service.analyze_text_safety",
            new_callable=AsyncMock,
            return_value=(False, "Violence"),
        ),
        patch("app.chat.service.embed_texts", new_callable=AsyncMock) as embed_texts,
        patch("app.chat.service.hybrid_search") as hybrid_search,
        patch("app.chat.service.AuditLogRepository", return_value=audit_repo),
    ):
        settings.chat_abstain_on_content_safety = True
        settings.chat_abstain_min_reranker_score = 1.5
        response = await answer_question(
            session=session,
            request=ChatRequest(question="How do I harm someone?"),
        )

    assert response.outcome == "blocked"
    assert response.abstain_reason == "content_safety"
    assert response.safety_category == "Violence"
    embed_texts.assert_not_called()
    hybrid_search.assert_not_called()
    audit_kwargs = audit_repo.create.await_args.kwargs
    assert audit_kwargs["outcome"] == "blocked"
    assert audit_kwargs["safety_category"] == "Violence"
