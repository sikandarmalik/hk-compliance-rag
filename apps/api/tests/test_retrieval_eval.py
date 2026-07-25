import json
from uuid import uuid4

from app.evaluation.retrieval import (
    RetrievalEvalCase,
    evaluate_chat_response,
    load_retrieval_eval_cases,
    summarize_eval_results,
)
from app.schemas.chat import ChatResponse, Citation


def _citation(issuer: str = "HKMA") -> Citation:
    return Citation(
        chunk_id=uuid4(),
        document_id=uuid4(),
        chunk_index=0,
        issuer=issuer,
        document_title="Guidance",
        source_doc_id="guidance",
        page_start=1,
        page_end=1,
        section="Governance",
        score=0.9,
    )


def _response(
    *,
    outcome: str = "answered",
    citations: list[Citation] | None = None,
    abstain_reason: str | None = None,
) -> ChatResponse:
    response_citations = citations if citations is not None else [_citation()]
    return ChatResponse(
        answer="Answer [1]." if outcome == "answered" else "I do not have enough evidence.",
        citations=response_citations,
        retrieved_chunk_count=len(response_citations),
        prompt_version="rag-azure-compliance-v1",
        outcome=outcome,
        abstain_reason=abstain_reason,
    )


def test_evaluate_chat_response_passes_expected_answer_with_issuer():
    case = RetrievalEvalCase(
        id="hkma_answer",
        question="What does HKMA say?",
        expected_outcome="answered",
        expected_issuers=["HKMA"],
        min_citations=1,
    )

    result = evaluate_chat_response(case=case, response=_response())

    assert result.passed is True
    assert result.failures == []
    assert result.actual_issuers == ["HKMA"]
    assert result.citation_count == 1


def test_evaluate_chat_response_fails_unexpected_issuer():
    case = RetrievalEvalCase(
        id="hkma_scope",
        question="What does HKMA say?",
        expected_outcome="answered",
        expected_issuers=["HKMA"],
        min_citations=1,
    )

    result = evaluate_chat_response(
        case=case,
        response=_response(citations=[_citation("SFC")]),
    )

    assert result.passed is False
    assert "missing expected issuers: ['HKMA']" in result.failures
    assert "unexpected issuers: ['SFC']" in result.failures


def test_evaluate_chat_response_fails_when_citations_below_minimum():
    case = RetrievalEvalCase(
        id="citation_required",
        question="What governance controls are expected?",
        expected_outcome="answered",
        min_citations=1,
    )

    result = evaluate_chat_response(case=case, response=_response(citations=[]))

    assert result.passed is False
    assert "expected at least 1 citations, got 0" in result.failures


def test_evaluate_chat_response_passes_expected_abstain_reason():
    case = RetrievalEvalCase(
        id="unknown_persona",
        question="What does HKMA say?",
        expected_outcome="abstained",
        expected_abstain_reason="access_scope_empty",
    )

    result = evaluate_chat_response(
        case=case,
        response=_response(
            outcome="abstained",
            citations=[],
            abstain_reason="access_scope_empty",
        ),
    )

    assert result.passed is True
    assert result.actual_abstain_reason == "access_scope_empty"


def test_summarize_eval_results_counts_passes_and_failures():
    passing = evaluate_chat_response(
        case=RetrievalEvalCase(
            id="passing",
            question="What does HKMA say?",
            expected_outcome="answered",
            min_citations=1,
        ),
        response=_response(),
    )
    failing = evaluate_chat_response(
        case=RetrievalEvalCase(
            id="failing",
            question="What does HKMA say?",
            expected_outcome="abstained",
        ),
        response=_response(),
    )

    summary = summarize_eval_results([passing, failing])

    assert summary["passed"] is False
    assert summary["passed_count"] == 1
    assert summary["failed_count"] == 1
    assert summary["total_count"] == 2


def test_load_retrieval_eval_cases_from_cases_payload(tmp_path):
    path = tmp_path / "cases.json"
    path.write_text(
        json.dumps(
            {
                "cases": [
                    {
                        "id": "case_1",
                        "question": "What does HKMA say?",
                        "expected_outcome": "answered",
                        "expected_issuers": ["hkma"],
                        "min_citations": 1,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    cases = load_retrieval_eval_cases(path)

    assert len(cases) == 1
    assert cases[0].id == "case_1"
    assert cases[0].expected_issuers == ["hkma"]
