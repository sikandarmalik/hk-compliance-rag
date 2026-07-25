import json
from pathlib import Path

from pydantic import BaseModel, Field

from app.schemas.chat import ChatResponse


class RetrievalEvalCase(BaseModel):
    id: str
    question: str
    expected_outcome: str
    persona: str | None = None
    allowed_issuers: list[str] | None = None
    expected_issuers: list[str] = Field(default_factory=list)
    expected_abstain_reason: str | None = None
    min_citations: int = 0


class RetrievalEvalResult(BaseModel):
    id: str
    passed: bool
    failures: list[str]
    expected_outcome: str
    actual_outcome: str | None
    expected_issuers: list[str]
    actual_issuers: list[str]
    expected_abstain_reason: str | None = None
    actual_abstain_reason: str | None = None
    citation_count: int = 0
    retrieved_chunk_count: int = 0
    safety_category: str | None = None
    error: str | None = None


def load_retrieval_eval_cases(path: Path) -> list[RetrievalEvalCase]:
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)

    raw_cases = payload.get("cases") if isinstance(payload, dict) else payload
    if not isinstance(raw_cases, list):
        raise ValueError("retrieval eval payload must be a list or contain a 'cases' list")

    return [RetrievalEvalCase.model_validate(item) for item in raw_cases]


def evaluate_chat_response(
    *,
    case: RetrievalEvalCase,
    response: ChatResponse,
) -> RetrievalEvalResult:
    failures: list[str] = []
    actual_issuers = _citation_issuers(response)

    if response.outcome != case.expected_outcome:
        failures.append(
            f"expected outcome {case.expected_outcome!r}, got {response.outcome!r}"
        )

    if case.expected_abstain_reason and response.abstain_reason != case.expected_abstain_reason:
        failures.append(
            "expected abstain reason "
            f"{case.expected_abstain_reason!r}, got {response.abstain_reason!r}"
        )

    if len(response.citations) < case.min_citations:
        failures.append(
            f"expected at least {case.min_citations} citations, got {len(response.citations)}"
        )

    if case.expected_issuers and response.citations:
        expected_issuers = _normalize_issuers(case.expected_issuers)
        actual_issuer_set = set(actual_issuers)
        missing_issuers = sorted(set(expected_issuers) - actual_issuer_set)
        unexpected_issuers = sorted(actual_issuer_set - set(expected_issuers))

        if missing_issuers:
            failures.append(f"missing expected issuers: {missing_issuers}")
        if unexpected_issuers:
            failures.append(f"unexpected issuers: {unexpected_issuers}")

    return RetrievalEvalResult(
        id=case.id,
        passed=not failures,
        failures=failures,
        expected_outcome=case.expected_outcome,
        actual_outcome=response.outcome,
        expected_issuers=_normalize_issuers(case.expected_issuers),
        actual_issuers=actual_issuers,
        expected_abstain_reason=case.expected_abstain_reason,
        actual_abstain_reason=response.abstain_reason,
        citation_count=len(response.citations),
        retrieved_chunk_count=response.retrieved_chunk_count,
        safety_category=response.safety_category,
    )


def failed_eval_result(case: RetrievalEvalCase, error: Exception) -> RetrievalEvalResult:
    return RetrievalEvalResult(
        id=case.id,
        passed=False,
        failures=[f"{error.__class__.__name__}: {error}"],
        expected_outcome=case.expected_outcome,
        actual_outcome=None,
        expected_issuers=_normalize_issuers(case.expected_issuers),
        actual_issuers=[],
        expected_abstain_reason=case.expected_abstain_reason,
        error=f"{error.__class__.__name__}: {error}",
    )


def summarize_eval_results(results: list[RetrievalEvalResult]) -> dict:
    passed = sum(1 for result in results if result.passed)
    return {
        "passed": passed == len(results),
        "passed_count": passed,
        "failed_count": len(results) - passed,
        "total_count": len(results),
        "results": [result.model_dump(mode="json") for result in results],
    }


def _citation_issuers(response: ChatResponse) -> list[str]:
    issuers = [citation.issuer for citation in response.citations if citation.issuer]
    return _normalize_issuers(issuers)


def _normalize_issuers(issuers: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for issuer in issuers:
        value = issuer.strip().upper()
        if value and value not in seen:
            normalized.append(value)
            seen.add(value)
    return normalized
