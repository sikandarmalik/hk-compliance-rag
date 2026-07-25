# Architecture

HK Compliance RAG — Azure-focused backend MVP for cited compliance retrieval over public HKMA/SFC regulatory documents.

## Overview

A compliance research assistant backend that answers questions with mandatory citations from a curated public corpus. The current repository demonstrates the backend/platform layer: document registry, PDF ingest, Azure AI Search indexing, governed chat, safety gates, audit evidence, and reconciliation tooling.

The project is active and intentionally phased. The backend MVP is complete through Phase 3B; Phase 4 retrieval governance is in progress. The target completion window for the portfolio end-to-end version is 08/2026, covering frontend, retrieval governance, eval checks, and deployment documentation. Production banking controls remain documented gaps, not implied finished work.

## Components

| Layer | Technology | Status | Role |
|-------|------------|--------|------|
| API | FastAPI | Built | `/v1/chat`, documents, ingest/embed triggers, readiness, audit |
| Worker | ARQ + Redis | Built | Async PDF ingest and Azure AI Search indexing |
| Storage | Azure Blob Storage / Azurite | Built | Raw PDFs, processed chunks, preview URLs |
| Retrieval | Azure AI Search | Built | Hybrid vector + keyword + semantic ranker retrieval |
| LLM | Azure OpenAI | Built | Embeddings and cited answer generation |
| Safety | Azure Content Safety | Built | Deterministic abstain/block on unsafe input/output |
| Database | Postgres | Built | Metadata, chunks, ingest jobs, audit, Search indexing state |
| Web | Next.js 15 | Planned Phase 5 | Chat UI, citations panel, admin workflows |
| Observability | Langfuse + structlog | Planned Phase 6 | Traces, dashboards, operational diagnostics |
| Eval | RAGAS + CI | Planned Phase 7 | Golden-set quality gate on PRs |

## Data flow

```
PDF upload → Azure Blob raw/ → ingest worker → parse/chunk → Postgres metadata
           → embed worker → Azure OpenAI embeddings → Azure AI Search index
User query → Content Safety → hybrid retrieve (vector + keyword + semantic ranker)
           → reranker threshold → Azure OpenAI answer → Content Safety → citations + audit
```

## Phase Status

- [x] Phase 0: Scaffold (docker-compose, /health, /ready, Alembic schema)
- [x] Phase 1: Storage foundation (Blob upload, document registry, SAS preview)
- [x] Phase 2A: Ingest worker (ARQ, parse, chunk, structured job errors)
- [x] Legacy Phase 2B/3: Retired OpenAI + pgvector + S3-compatible implementation
- [x] Phase 3A: Azure platform migration (Blob, Azure OpenAI, Azure AI Search, Content Safety hook)
- [x] Phase 3B: Azure stabilization (readiness, safety posture, audit evidence, Search reconciliation)
- [ ] Phase 4 (in progress): Retrieval governance (issuer/persona scopes, threshold calibration, prompt-injection red-team; see `docs/RETRIEVAL_GOVERNANCE.md`)
- [ ] Phase 5: Frontend (chat UI, citations panel, document/admin workflow)
- [ ] Phase 6: Observability + ops (traces, dashboards, runbooks)
- [ ] Phase 7: Eval + CI gate (golden questions, retrieval regression thresholds)
- [ ] Phase 8: Deployable Azure reference architecture

## Current Backend Baseline

Phase 3B exists because the Azure migration changed the trust boundary. The app now depends on a derived Azure AI Search index rather than Postgres vectors, so production-pattern controls are needed before more product surface is added.

- `/ready` reports Postgres, Redis, Blob Storage, Azure AI Search, Azure OpenAI, and Content Safety posture.
- Content Safety is allowed to be degraded in development but fails closed when required outside development.
- A deterministic persona-to-issuer policy narrows retrieval scope before Azure AI Search is queried.
- Chat audit logs store outcome, abstain reason, safety category, and retrieval evidence.
- `scripts/reconcile_search.py` reports or repairs drift between Postgres chunk rows and Azure AI Search documents.

## Not Yet Production Complete

The repository is explicit about remaining enterprise gaps:

- No real SSO/RBAC yet; persona and issuer scope are represented through request/header fields.
- No frontend yet; API and worker are the current deliverables.
- No production deployment automation, private networking, Key Vault integration, rate limiting, or DR runbooks.
- No production-sized eval gate yet; Phase 4/7 cover retrieval calibration and CI quality checks.

See `docs/PRODUCTION_GAPS.md` for the full list.

## Current Request Flow

```mermaid
flowchart LR
  userQuery["User question"] --> inputSafety["Input Content Safety"]
  inputSafety --> embedding["Azure OpenAI embedding"]
  embedding --> search["Azure AI Search hybrid retrieval"]
  search --> threshold["Reranker threshold"]
  threshold --> chatModel["Azure OpenAI chat"]
  chatModel --> outputSafety["Output Content Safety"]
  outputSafety --> audit["Audit outcome and retrieval evidence"]
  audit --> response["Answer, citations, outcome"]
```

## Azure Service Wrappers

| Module | Responsibility |
|--------|----------------|
| `app/storage/blob.py` | Azure Blob upload/download + SAS preview URLs |
| `app/search/client.py` | Azure AI Search index lifecycle, hybrid retrieval, issuer filters |
| `app/embeddings/client.py` | Azure OpenAI embedding deployment |
| `app/llm/client.py` | Azure OpenAI chat deployment |
| `app/llm/content_safety.py` | Azure Content Safety abstain gate + degraded-mode posture |
| `app/embed/pipeline.py` | Embed batches + Search/Postgres reconciliation |

## Design References

- shadcn AI RAG Search (split panel layout)
- Glean / Harvey citation UX
- HKMA institutional tone (navy/slate palette)

UI implementation is planned for Phase 5.
