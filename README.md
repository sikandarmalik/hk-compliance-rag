# HK Compliance RAG

Platform-ready compliance RAG assistant on public HKMA/SFC documents.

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

## Layout

```
hk-compliance-rag/
├── apps/
│   └── api/           # FastAPI backend
├── infra/             # Docker Compose (Postgres, Redis, MinIO)
├── data/
│   └── manifests/     # Document registry
├── docs/              # Architecture and ops docs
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

### Phase 1 — Document registry

```bash
# Fetch PDFs on host (before seed)
python3 scripts/fetch_sources.py

# Seed from manifest (Docker)
docker exec hk-rag-api python scripts/seed_documents.py

# List documents
curl http://localhost:8000/v1/documents

# Preview URL
curl http://localhost:8000/v1/documents/<id>/preview-url
```

### Phase 2A — Ingest pipeline

```bash
# Seed + queue ingest for all pending documents
docker exec hk-rag-api python scripts/seed_documents.py --ingest

# Or ingest a single document
curl -X POST http://localhost:8000/v1/documents/<id>/ingest

# Poll job status
curl http://localhost:8000/v1/ingest-jobs/<job_id>
```

Stack runs `hk-rag-worker` (ARQ) alongside the API. Documents move `pending → indexing → indexed`.

### Phase 2B — Embeddings

Set `OPENAI_API_KEY` in `infra/.env` (and restart worker). After ingest, embeddings are queued automatically.

```bash
# Embed all indexed docs missing vectors
docker exec hk-rag-api python scripts/seed_documents.py --embed

# Or embed a single document
curl -X POST http://localhost:8000/v1/documents/<id>/embed

# Verify in Postgres (all chunks should have non-null embedding)
docker exec hk-rag-postgres psql -U hkrag -d hkrag -c \
  "SELECT COUNT(*) AS total, COUNT(embedding) AS embedded FROM chunks;"
```
