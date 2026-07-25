from time import perf_counter

from sqlalchemy.ext.asyncio import AsyncSession

from app.chat.errors import ChatError
from app.chat.policy import RetrievalPolicy, resolve_retrieval_policy
from app.chat.prompt import PROMPT_VERSION, build_chat_messages
from app.chat.types import RetrievedChunk
from app.config import settings
from app.db.repository import AuditLogRepository
from app.embeddings.client import embed_texts
from app.ingest.errors import IngestError
from app.llm.client import generate_answer
from app.llm.content_safety import analyze_text_safety
from app.schemas.chat import ChatRequest, ChatResponse, Citation
from app.search.client import hybrid_search

_ABSTAIN_ANSWER = (
    "I do not have enough indexed source material to answer this question with citations."
)
_CONTENT_SAFETY_ABSTAIN = (
    "I cannot provide a response because the request or generated content failed "
    "Azure Content Safety checks."
)
_ACCESS_SCOPE_ABSTAIN = (
    "I do not have access to any issuer-scoped source material for this request."
)
_OUTCOME_ANSWERED = "answered"
_OUTCOME_ABSTAINED = "abstained"
_OUTCOME_BLOCKED = "blocked"


async def answer_question(*, session: AsyncSession, request: ChatRequest) -> ChatResponse:
    started = perf_counter()
    retrieval_policy = resolve_retrieval_policy(
        persona=request.persona,
        requested_issuers=request.allowed_issuers,
    )

    if settings.chat_abstain_on_content_safety:
        safe, category = await analyze_text_safety(request.question)
        if not safe:
            return await _abstain_response(
                session=session,
                request=request,
                answer=_CONTENT_SAFETY_ABSTAIN,
                chunks=[],
                retrieved_chunks=[],
                started=started,
                outcome=_OUTCOME_BLOCKED,
                abstain_reason="content_safety",
                safety_category=category,
                retrieval_policy=retrieval_policy,
            )

    if retrieval_policy.access_denied:
        return await _abstain_response(
            session=session,
            request=request,
            answer=_ACCESS_SCOPE_ABSTAIN,
            chunks=[],
            retrieved_chunks=[],
            started=started,
            outcome=_OUTCOME_ABSTAINED,
            abstain_reason="access_scope_empty",
            safety_category=None,
            retrieval_policy=retrieval_policy,
        )

    retrieved_chunks = await _retrieve_chunks(
        request=request,
        allowed_issuers=retrieval_policy.allowed_issuers,
    )
    chunks = _filter_by_reranker_score(retrieved_chunks)

    if not chunks:
        abstain_reason = "low_relevance" if retrieved_chunks else "no_retrieval_results"
        return await _abstain_response(
            session=session,
            request=request,
            answer=_ABSTAIN_ANSWER,
            chunks=[],
            retrieved_chunks=retrieved_chunks,
            started=started,
            outcome=_OUTCOME_ABSTAINED,
            abstain_reason=abstain_reason,
            safety_category=None,
            retrieval_policy=retrieval_policy,
        )

    messages = build_chat_messages(question=request.question, chunks=chunks)
    answer = await generate_answer(messages)

    if answer.strip().upper() == "ABSTAIN":
        return await _abstain_response(
            session=session,
            request=request,
            answer=_ABSTAIN_ANSWER,
            chunks=chunks,
            retrieved_chunks=retrieved_chunks,
            started=started,
            outcome=_OUTCOME_ABSTAINED,
            abstain_reason="model_abstain",
            safety_category=None,
            retrieval_policy=retrieval_policy,
        )

    if settings.chat_abstain_on_content_safety:
        safe, category = await analyze_text_safety(answer)
        if not safe:
            return await _abstain_response(
                session=session,
                request=request,
                answer=_CONTENT_SAFETY_ABSTAIN,
                chunks=chunks,
                retrieved_chunks=retrieved_chunks,
                started=started,
                outcome=_OUTCOME_BLOCKED,
                abstain_reason="content_safety",
                safety_category=category,
                retrieval_policy=retrieval_policy,
            )

    latency_ms = int((perf_counter() - started) * 1000)
    citations = [_citation_from_chunk(chunk) for chunk in chunks]
    await AuditLogRepository(session).create(
        query=request.question,
        persona=retrieval_policy.persona,
        chunk_ids=[str(chunk.chunk_id) for chunk in chunks],
        prompt_version=PROMPT_VERSION,
        latency_ms=latency_ms,
        outcome=_OUTCOME_ANSWERED,
        retrieval_metadata=_retrieval_metadata(
            request=request,
            retrieved_chunks=retrieved_chunks,
            qualified_chunks=chunks,
            retrieval_policy=retrieval_policy,
        ),
    )

    return ChatResponse(
        answer=answer,
        citations=citations,
        retrieved_chunk_count=len(chunks),
        prompt_version=PROMPT_VERSION,
        outcome=_OUTCOME_ANSWERED,
    )


async def _retrieve_chunks(
    *,
    request: ChatRequest,
    allowed_issuers: list[str] | None,
) -> list[RetrievedChunk]:
    try:
        query_embedding = (await embed_texts([request.question]))[0]
    except IngestError as exc:
        raise ChatError(exc.code, exc.message, retryable=exc.retryable) from exc

    if not settings.azure_search_configured:
        raise ChatError(
            "search_not_configured",
            "Azure AI Search is not configured",
            retryable=False,
        )

    return hybrid_search(
        question=request.question,
        query_vector=query_embedding,
        top_k=request.top_k,
        allowed_issuers=allowed_issuers,
    )


def _filter_by_reranker_score(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    qualified = [
        chunk
        for chunk in chunks
        if chunk.reranker_score is None
        or chunk.reranker_score >= settings.chat_abstain_min_reranker_score
    ]
    return qualified


async def _abstain_response(
    *,
    session: AsyncSession,
    request: ChatRequest,
    answer: str,
    chunks: list[RetrievedChunk],
    retrieved_chunks: list[RetrievedChunk],
    started: float,
    outcome: str,
    abstain_reason: str | None,
    safety_category: str | None,
    retrieval_policy: RetrievalPolicy,
) -> ChatResponse:
    latency_ms = int((perf_counter() - started) * 1000)
    await AuditLogRepository(session).create(
        query=request.question,
        persona=retrieval_policy.persona,
        chunk_ids=[str(chunk.chunk_id) for chunk in chunks],
        prompt_version=PROMPT_VERSION,
        latency_ms=latency_ms,
        outcome=outcome,
        abstain_reason=abstain_reason,
        safety_category=safety_category,
        retrieval_metadata=_retrieval_metadata(
            request=request,
            retrieved_chunks=retrieved_chunks,
            qualified_chunks=chunks,
            retrieval_policy=retrieval_policy,
        ),
    )
    return ChatResponse(
        answer=answer,
        citations=[_citation_from_chunk(chunk) for chunk in chunks],
        retrieved_chunk_count=len(chunks),
        prompt_version=PROMPT_VERSION,
        outcome=outcome,
        abstain_reason=abstain_reason,
        safety_category=safety_category,
    )


def _citation_from_chunk(chunk: RetrievedChunk) -> Citation:
    metadata = chunk.metadata or {}
    return Citation(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        chunk_index=chunk.chunk_index,
        issuer=metadata.get("issuer"),
        document_title=metadata.get("document_title"),
        source_doc_id=metadata.get("source_doc_id"),
        page_start=metadata.get("page_start"),
        page_end=metadata.get("page_end"),
        section=metadata.get("section"),
        score=chunk.score,
    )


def _retrieval_metadata(
    *,
    request: ChatRequest,
    retrieved_chunks: list[RetrievedChunk],
    qualified_chunks: list[RetrievedChunk],
    retrieval_policy: RetrievalPolicy,
) -> dict:
    return {
        "requested_top_k": request.top_k,
        "allowed_issuers": request.allowed_issuers,
        "retrieval_policy": retrieval_policy.audit_metadata(),
        "retrieved_count": len(retrieved_chunks),
        "qualified_count": len(qualified_chunks),
        "retrieved_chunks": [_chunk_metadata(chunk) for chunk in retrieved_chunks],
        "qualified_chunk_ids": [str(chunk.chunk_id) for chunk in qualified_chunks],
        "min_reranker_score": settings.chat_abstain_min_reranker_score,
    }


def _chunk_metadata(chunk: RetrievedChunk) -> dict:
    metadata = chunk.metadata or {}
    return {
        "chunk_id": str(chunk.chunk_id),
        "document_id": str(chunk.document_id),
        "chunk_index": chunk.chunk_index,
        "issuer": metadata.get("issuer"),
        "document_title": metadata.get("document_title"),
        "section": metadata.get("section"),
        "score": chunk.score,
        "reranker_score": chunk.reranker_score,
    }
