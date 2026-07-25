# HK Compliance RAG

Azure-focused compliance RAG backend for public HKMA/SFC regulatory documents.

This repository is an active portfolio-grade engineering project. The backend MVP is complete through **Phase 3B**: document registry, async PDF ingest, Azure AI Search indexing, cited chat responses, abstain logic, Content Safety checks, readiness posture, audit evidence, and Search/Postgres reconciliation. **Phase 4 retrieval governance** is in progress, followed by frontend, observability, eval CI, and deployment hardening.

It is not presented as a deployed bank product. Enterprise auth, private networking, production eval gates, formal security review, and deployment automation are intentionally tracked as future work in [`docs/PRODUCTION_GAPS.md`](./docs/PRODUCTION_GAPS.md).

## Current Status

**Current phase:** Backend MVP complete through Phase 3B; Phase 4 governance hardening is in progress.

**Target completion window:** 08/2026 for the portfolio end-to-end version, including frontend, retrieval governance, eval checks, and deployment documentation. This is a roadmap target rather than a production SLA.

What shines today:

- FastAPI backend with document, ingest, embed, readiness, and chat endpoints.
- ARQ + Redis worker pipeline for PDF ingest and Azure AI Search indexing.
- Azure Blob Storage for raw/processed documents, with Azurite for local storage emulation.
- Azure OpenAI embeddings and chat completions.
- Azure AI Search hybrid retrieval with vector search, keyword search, semantic ranker, issuer filters, and reranker-based abstain thresholds.
- Deterministic persona-to-issuer retrieval policy that prevents request filters from broadening known persona scopes.
- Lightweight golden-set retrieval eval runner for Phase 4 outcome/citation calibration, including prompt-injection seed cases.
- Azure Content Safety input/output gates with development vs production-like degraded-mode behavior.
- Postgres metadata, chunks, ingest job state, Search indexing state, and chat audit logs.
- Retrieval evidence in audit logs, including retrieved chunks, qualified chunks, reranker scores, safety outcomes, and abstain reasons.
- Reconciliation tooling to detect and repair drift between Postgres chunks and Azure AI Search documents.

Not built yet:

- Next.js frontend / citation review UI.
- Real SSO/RBAC beyond mock `X-Persona` and `X-Allowed-Issuers` headers.
- Langfuse-style observability dashboards.
- RAGAS/golden-set CI quality gates.
- Production Azure deployment, Key Vault, private endpoints, rate limiting, and DR runbooks.

## Architecture Snapshot

```text
PDF source -> Azure Blob raw/ -> ingest worker -> parse/chunk -> Postgres metadata
                                     |                         -> Blob processed artifacts
                                     v
                              embed worker -> Azure OpenAI embeddings -> Azure AI Search

User question -> Content Safety -> Azure OpenAI embedding -> Azure AI Search hybrid retrieval
              -> reranker threshold -> Azure OpenAI chat -> Content Safety -> citations + audit
```

Core stack:

- **API:** FastAPI, Pydantic, SQLAlchemy async, Alembic
- **Worker:** ARQ + Redis
- **Database:** Postgres for metadata, chunks, jobs, audit, and Search indexing state
- **Storage:** Azure Blob Storage, Azurite locally
- **Retrieval:** Azure AI Search hybrid vector/keyword/semantic retrieval
- **LLM:** Azure OpenAI embeddings + chat
- **Safety:** Azure Content Safety abstain/block posture
- **Corpus:** Public HKMA/SFC regulatory PDFs

See [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) for the full phase plan and [`docs/AZURE.md`](./docs/AZURE.md) for Azure service configuration.

## Repository Layout

```text
hk-compliance-rag/
├── apps/
│   └── api/           # FastAPI backend and ARQ worker
├── infra/             # Docker Compose for Postgres, Redis, Azurite, API, worker
├── data/
│   ├── manifests/     # Public HKMA/SFC document registry
│   └── raw/           # Local PDF corpus used for seeding
├── docs/              # Architecture, Azure, governance, source, and gap docs
└── scripts/           # Host-side corpus fetch scripts
```

## Quick Start

```bash
cd infra
cp .env.example .env
docker compose up -d --build
```

Verify the API process:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

`/health` confirms the API process is running. `/ready` checks Postgres, Redis, Blob Storage, Azure AI Search, Azure OpenAI, and Content Safety posture; it returns `503` until required Azure services are configured.

## Local API Development

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Run checks from `apps/api`:

```bash
pytest
ruff check .
```

## Working Flows

### 1. Fetch and Register Documents

```bash
python3 scripts/fetch_sources.py
docker exec hk-rag-api python scripts/seed_documents.py
curl http://localhost:8000/v1/documents
curl http://localhost:8000/v1/documents/<document_id>/preview-url
```

Preview URLs are time-limited **Azure Blob SAS links**.

### 2. Ingest PDFs

```bash
docker exec hk-rag-api python scripts/seed_documents.py --ingest
curl -X POST http://localhost:8000/v1/documents/<document_id>/ingest
curl http://localhost:8000/v1/ingest-jobs/<job_id>
```

The worker downloads the PDF from Blob, extracts text, chunks it with citation metadata, writes chunks to Postgres, and stores processed artifacts in Blob.

### 3. Index Chunks in Azure AI Search

Set `AZURE_OPENAI_*` and `AZURE_SEARCH_*` in `infra/.env`, then:

```bash
docker exec hk-rag-api python scripts/seed_documents.py --embed
curl -X POST http://localhost:8000/v1/documents/<document_id>/embed
```

The embed worker generates vectors with Azure OpenAI, creates/updates the Azure AI Search index, uploads chunk documents, and marks indexed chunks in Postgres.

### 4. Ask a Cited Compliance Question

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"What do the HKMA documents say about AI consumer protection?","top_k":5}'
```

Representative response shape:

```json
{
  "answer": "The HKMA expects institutions using AI to maintain consumer protection controls...[1]",
  "citations": [
    {
      "chunk_id": "uuid",
      "document_id": "uuid",
      "issuer": "HKMA",
      "document_title": "Consumer Protection in respect of Use of Generative Artificial Intelligence",
      "page_start": 1,
      "page_end": 2,
      "section": "Supervisory expectations",
      "score": 0.92
    }
  ],
  "retrieved_chunk_count": 1,
  "prompt_version": "rag-azure-compliance-v1",
  "outcome": "answered",
  "abstain_reason": null,
  "safety_category": null
}
```

If retrieval evidence is weak, unsafe, or insufficient, the API returns an abstain/block outcome instead of forcing an unsupported answer.

### 5. Reconcile Search Index Drift

```bash
docker exec hk-rag-api python scripts/reconcile_search.py <document_id>
docker exec hk-rag-api python scripts/reconcile_search.py <document_id> --repair
```

Postgres is the source of truth for documents and chunks. Azure AI Search is a derived retrieval index.

## Phase Roadmap

- [x] **Phase 0:** Scaffold FastAPI, Docker Compose, Postgres, Redis, health/readiness, Alembic.
- [x] **Phase 1:** Document registry, public HKMA/SFC corpus, Blob upload/download, SAS previews.
- [x] **Phase 2A:** Async PDF ingest worker, parser/chunker, structured ingest job errors.
- [x] **Legacy Phase 2B/3:** Earlier OpenAI + pgvector path built and retired.
- [x] **Phase 3A:** Azure migration to Blob, Azure OpenAI, Azure AI Search, and Content Safety hooks.
- [x] **Phase 3B:** Stabilized backend RAG baseline: readiness, safety posture, audit evidence, Search reconciliation.
- [ ] **Phase 4 (in progress):** Retrieval governance: issuer/persona scopes, threshold calibration, prompt-injection red-team tests.
- [ ] **Phase 5:** Frontend: chat UI, citations panel, document/admin workflow.
- [ ] **Phase 6:** Observability and ops: traces, dashboards, structured runbooks.
- [ ] **Phase 7:** Eval and CI gate: golden questions, retrieval quality checks, regression thresholds.
- [ ] **Phase 8:** Deployable Azure reference architecture.

## Documentation

- [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md): component map, phase status, request flow.
- [`docs/AZURE.md`](./docs/AZURE.md): Azure services, environment variables, Search index schema.
- [`docs/DATA_SOURCES.md`](./docs/DATA_SOURCES.md): HKMA/SFC source provenance.
- [`docs/RETRIEVAL_GOVERNANCE.md`](./docs/RETRIEVAL_GOVERNANCE.md): Phase 4 retrieval hardening plan.
- [`docs/PRODUCTION_GAPS.md`](./docs/PRODUCTION_GAPS.md): intentionally deferred bank-production controls.

## Positioning

This project is best read as a serious, ongoing backend/platform engineering build for regulated-domain RAG: it demonstrates ingestion, retrieval, safety, auditability, and Azure service integration today, while clearly separating portfolio MVP scope from production banking requirements.
