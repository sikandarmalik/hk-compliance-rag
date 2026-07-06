# Architecture

HK Compliance RAG — platform-ready MVP on public HKMA/SFC regulatory documents.

## Overview

A compliance research assistant that answers questions with mandatory citations from a curated public corpus. Built for platform teams to fork, swap corpus/auth, and extend.

## Components

| Layer | Technology | Role |
|-------|------------|------|
| Web | Next.js 15 | Chat UI, citations, admin |
| API | FastAPI | `/v1/chat`, ingest, readiness, audit |
| Worker | ARQ + Redis | Async PDF ingest + Azure AI Search indexing |
| Storage | Azure Blob Storage | Raw + processed documents |
| Retrieval | Azure AI Search | Hybrid vector + semantic ranker retrieval |
| LLM | Azure OpenAI | Embeddings + cited answer generation |
| Safety | Azure Content Safety | Deterministic abstain on unsafe input/output |
| Database | Postgres | Metadata, chunks, audit, Search indexing state |
| Observability | Langfuse + structlog | Traces and logs |
| Eval | RAGAS + CI | Quality gate on PRs |

## Data flow

```
PDF upload → Azure Blob raw/ → ingest worker → parse/chunk → Postgres metadata
           → embed worker → Azure OpenAI embeddings → Azure AI Search index
User query → Content Safety → hybrid retrieve (vector + keyword + semantic ranker)
           → reranker threshold → Azure OpenAI answer → Content Safety → citations + audit
```

## Phase status

- [x] Phase 0: Scaffold (docker-compose, /health, /ready, Alembic schema)
- [x] Phase 1: Storage foundation (Blob upload, document registry, SAS preview)
- [x] Phase 2A: Ingest worker (ARQ, parse, chunk, structured job errors)
- [x] Legacy Phase 2B/3: Retired OpenAI + pgvector + S3-compatible implementation
- [x] Phase 3A: Azure platform migration (Blob, Azure OpenAI, Azure AI Search, Content Safety hook)
- [x] Phase 3B: Azure stabilization (readiness, safety posture, audit evidence, Search reconciliation)
- [ ] Phase 4: Retrieval governance (issuer filters, eval thresholds, prompt-injection red-team; see `docs/RETRIEVAL_GOVERNANCE.md`)
- [ ] Phase 5: Frontend
- [ ] Phase 6: Observability + ops
- [ ] Phase 7: Eval + CI gate
- [ ] Phase 8: Deploy

## Phase 3B stabilization baseline

Phase 3B exists because the Azure migration changed the trust boundary. The app now depends on a derived Azure AI Search index rather than Postgres vectors, so production-pattern controls are needed before more product surface is added.

- `/ready` reports Postgres, Redis, Blob Storage, Azure AI Search, Azure OpenAI, and Content Safety posture.
- Content Safety is allowed to be degraded in development but fails closed when required outside development.
- Chat audit logs store outcome, abstain reason, safety category, and retrieval evidence.
- `scripts/reconcile_search.py` reports or repairs drift between Postgres chunk rows and Azure AI Search documents.

## Current request flow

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

## Azure service wrappers

| Module | Responsibility |
|--------|----------------|
| `app/storage/blob.py` | Azure Blob upload/download + SAS preview URLs |
| `app/search/client.py` | Azure AI Search index lifecycle, hybrid retrieval, issuer filters |
| `app/embeddings/client.py` | Azure OpenAI embedding deployment |
| `app/llm/client.py` | Azure OpenAI chat deployment |
| `app/llm/content_safety.py` | Azure Content Safety abstain gate + degraded-mode posture |
| `app/embed/pipeline.py` | Embed batches + Search/Postgres reconciliation |

## Design references

- shadcn AI RAG Search (split panel layout)
- Glean / Harvey citation UX
- HKMA institutional tone (navy/slate palette)

See `docs/ui-references/` (Phase 5) for screenshots.
