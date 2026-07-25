# HK Compliance RAG — API

FastAPI backend and ARQ worker for the HK Compliance RAG project.

This package is the current core deliverable of the repository: document registry, PDF ingest, Azure AI Search indexing, cited chat, Content Safety gating, readiness checks, and audit logging. The frontend, production deployment, enterprise auth, observability dashboards, and eval CI gates are planned in later phases from the root roadmap.

## Run via Docker (recommended)

From the project root (`hk-compliance-rag/`):

```bash
cd infra
cp .env.example .env
docker compose up -d --build
```

## Run locally (Python 3.11+)

```bash
cd hk-compliance-rag/apps/api
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Verify

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

`/health` confirms the API process is running. `/ready` reports dependency posture for Postgres, Redis, Blob Storage, Azure AI Search, Azure OpenAI, and Content Safety.

## Tests

```bash
pytest
ruff check .
```

## Retrieval Governance Eval

```bash
python scripts/evaluate_retrieval.py
```

The eval runner uses `evals/retrieval_golden.json` and calls the live chat stack, so it requires the same configured Postgres, Azure OpenAI, Azure AI Search, and Content Safety posture as `/v1/chat`.

## Main Modules

- `app/routes/`: HTTP API surface for health, documents, ingest jobs, embed triggers, and chat.
- `app/ingest/`: PDF parsing, chunking, and ingest orchestration.
- `app/embed/`: batch embedding and Azure AI Search indexing/reconciliation.
- `app/chat/`: retrieval, prompt assembly, abstain logic, citations, and audit writes.
- `app/evaluation/`: lightweight retrieval governance scoring helpers.
- `app/storage/`: Azure Blob key conventions, upload/download, and SAS preview URLs.
- `app/search/`: Azure AI Search index lifecycle, document upserts, hybrid retrieval, and issuer filters.
- `app/llm/`: Azure OpenAI chat plus Azure Content Safety integration.
- `app/db/`: SQLAlchemy models, repositories, sessions, and Alembic migrations.
- `app/worker/`: ARQ task registration and retry wrappers.
