# HK Compliance RAG — API

FastAPI backend for the compliance RAG platform.

## Run via Docker (recommended)

From the project root (`hk-compliance-rag/`):

```bash
cd infra
cp .env.example .env
docker compose up -d --build
```

Or from the monorepo root: `pnpm hk-rag:up`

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

## Tests

```bash
pytest
ruff check .
```
