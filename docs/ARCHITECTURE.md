# Architecture

HK Compliance RAG — platform-ready MVP on public HKMA/SFC regulatory documents.

## Overview

A compliance research assistant that answers questions with mandatory citations from a curated public corpus. Built for platform teams to fork, swap corpus/auth, and extend.

## Components

| Layer | Technology | Role |
|-------|------------|------|
| Web | Next.js 15 | Chat UI, citations, admin |
| API | FastAPI | `/v1/chat`, ingest, audit |
| Worker | ARQ + Redis | Async PDF ingest + embedding pipeline |
| Storage | S3 / MinIO | Raw + processed documents |
| Database | Postgres + pgvector | Metadata, chunks, audit |
| Observability | Langfuse + structlog | Traces and logs |
| Eval | RAGAS + CI | Quality gate on PRs |

## Data flow

```
PDF upload → S3 raw/ → ingest worker → parse/chunk/embed → Postgres + S3 processed/
User query → hybrid retrieve → rerank → generate with citations → audit log
```

## Phase status

- [x] Phase 0: Scaffold (docker-compose, /health, /ready, Alembic schema)
- [x] Phase 1: Storage foundation (S3 upload, document registry, presigned preview)
- [x] Phase 2A: Ingest worker (ARQ, parse, chunk, structured job errors)
- [x] Phase 2B: Embeddings (OpenAI, auto-enqueue after ingest, HNSW index)
- [ ] Phase 3: Basic RAG
- [ ] Phase 4: Production retrieval (hybrid + rerank + abstain)
- [ ] Phase 5: Frontend
- [ ] Phase 6: Observability + ops
- [ ] Phase 7: Eval + CI gate
- [ ] Phase 8: Deploy

## Design references

- shadcn AI RAG Search (split panel layout)
- Glean / Harvey citation UX
- HKMA institutional tone (navy/slate palette)

See `docs/ui-references/` (Phase 5) for screenshots.
