# HK Compliance RAG

Platform-ready compliance RAG assistant on public HKMA/SFC documents, built on Microsoft Azure.

## Quick start

```bash
# From monorepo root
pnpm hk-rag:up

# Or from this directory
cd infra
cp .env.example .env
docker compose up -d --build
```

Verify:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

`/ready` returns `503` until required Azure services are configured; `/health` only confirms the API process is up.

## Azure stack

| Concern | Service |
|---------|---------|
| Document storage | Azure Blob Storage (Azurite locally) |
| Retrieval | Azure AI Search (hybrid + semantic ranker) |
| Embeddings + chat | Azure OpenAI |
| Safety abstain | Azure Content Safety |

See [docs/AZURE.md](./docs/AZURE.md) for environment variables and index schema.

## Layout

```
hk-compliance-rag/
├── apps/
│   └── api/           # FastAPI backend
├── infra/             # Docker Compose (Postgres, Redis, Azurite)
├── data/
│   └── manifests/     # Document registry
├── docs/              # Architecture and Azure ops docs
└── packages/          # Shared packages (eval, etc. — later phases)
```

## Local API development (Python 3.11+)

```bash
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Phase status

See [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md).

The project has been rebaselined after the Azure migration:

- **Phase 3A complete**: Azure platform migration from S3/pgvector/OpenAI to Blob, Azure AI Search, Azure OpenAI, and Content Safety.
- **Phase 3B current**: Azure stabilization and trust hardening before frontend/deploy work.
- **Phase 4 next**: retrieval governance, issuer filters, threshold calibration, and prompt-injection tests.

### Phase 1 — Document registry

```bash
python3 scripts/fetch_sources.py
docker exec hk-rag-api python scripts/seed_documents.py
curl http://localhost:8000/v1/documents
curl http://localhost:8000/v1/documents/<id>/preview-url
```

Preview URLs are **Azure Blob SAS links**.

### Phase 2A — Ingest pipeline

```bash
docker exec hk-rag-api python scripts/seed_documents.py --ingest
curl -X POST http://localhost:8000/v1/documents/<id>/ingest
curl http://localhost:8000/v1/ingest-jobs/<job_id>
```

### Phase 3A — Azure AI Search indexing

Set `AZURE_OPENAI_*` and `AZURE_SEARCH_*` in `infra/.env`, then:

```bash
docker exec hk-rag-api python scripts/seed_documents.py --embed
curl -X POST http://localhost:8000/v1/documents/<id>/embed
```

### Phase 3B — Stabilized RAG chat

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"What do the HKMA documents say about AI consumer protection?","top_k":5}'
```

Retrieval uses **Azure AI Search hybrid vector search** with semantic ranking and deterministic abstain thresholds.

Phase 3B hardening adds:

- `/ready` checks for Blob, Search, Postgres, Redis, Azure OpenAI, and Content Safety posture.
- Chat responses include `outcome`, `abstain_reason`, and `safety_category`.
- Audit logs include retrieval evidence, reranker scores, and answer/block/abstain outcome.
- Search/Postgres drift can be checked and repaired:

```bash
docker exec hk-rag-api python scripts/reconcile_search.py <document_id>
docker exec hk-rag-api python scripts/reconcile_search.py <document_id> --repair
```
