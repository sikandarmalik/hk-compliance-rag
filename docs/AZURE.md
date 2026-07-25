# Azure Platform Guide

HK Compliance RAG runs on a Microsoft Azure-aligned stack for production and Azurite-backed local development.

## Service map

| Capability | Azure service | Local dev |
|------------|---------------|-----------|
| Document storage | Azure Blob Storage | Azurite |
| Chunk retrieval | Azure AI Search (hybrid + semantic ranker) | Azure AI Search dev service |
| Embeddings | Azure OpenAI embedding deployment | Azure OpenAI dev resource |
| Answer generation | Azure OpenAI chat deployment | Azure OpenAI dev resource |
| Safety gate | Azure Content Safety | Optional dev resource |
| Metadata / audit | Azure Database for PostgreSQL | Docker Postgres |

## Required environment variables

### Blob Storage
- `AZURE_STORAGE_CONNECTION_STRING` or (`AZURE_STORAGE_ACCOUNT_NAME` + `AZURE_STORAGE_ACCOUNT_KEY`)
- `AZURE_BLOB_CONTAINER`
- `AZURE_BLOB_PUBLIC_ENDPOINT` for browser-facing SAS URLs

### Azure OpenAI
- `AZURE_OPENAI_ENDPOINT`
- `AZURE_OPENAI_API_KEY`
- `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`
- `AZURE_OPENAI_CHAT_DEPLOYMENT`

### Azure AI Search
- `AZURE_SEARCH_ENDPOINT`
- `AZURE_SEARCH_API_KEY`
- `AZURE_SEARCH_INDEX_NAME`

### Azure Content Safety
- `AZURE_CONTENT_SAFETY_ENDPOINT`
- `AZURE_CONTENT_SAFETY_API_KEY`

## Retrieval behavior

Chat retrieval uses Azure AI Search with:
1. **Vector query** over `content_vector`
2. **Keyword query** over `content`
3. **Semantic ranker** (`@search.reranker_score`)
4. **Deterministic abstain** when reranker score is below `CHAT_ABSTAIN_MIN_RERANKER_SCORE`
5. **Issuer filters** resolved from persona policy plus `allowed_issuers` / `X-Allowed-Issuers`

Chat responses include:
- `outcome`: `answered`, `abstained`, or `blocked`
- `abstain_reason`: `no_retrieval_results`, `low_relevance`, `model_abstain`, or `content_safety`
- `safety_category`: Azure Content Safety category or posture code when blocked

## Readiness and degraded mode

`GET /ready` reports:
- Postgres
- Redis
- Blob Storage
- Azure AI Search
- Azure OpenAI configuration
- Content Safety posture

Content Safety behavior is intentionally environment-sensitive:
- In local development (`APP_ENV=development`, `dev`, `local`, or `test`), missing Content Safety credentials are reported as degraded but allowed.
- Outside development, when chat safety checks are enabled, missing/disabled/unavailable Content Safety fails closed and chat returns a safety abstain response.

This keeps local iteration cheap while preventing a silent fail-open posture in production-like environments.

## Document preview

`GET /v1/documents/{id}/preview-url` returns a time-limited **Blob SAS URL** instead of an AWS presigned URL.

## Index schema

Azure AI Search index fields:
- `chunk_id` (key)
- `document_id`, `chunk_index`
- `content` (searchable)
- `content_vector` (HNSW / vector profile)
- `issuer`, `document_title`, `source_doc_id`, `section`, `page_start`, `page_end`

The embed worker creates/updates this index automatically via `ensure_search_index()`.

## Search reconciliation

Postgres is the system of record for documents and chunks. Azure AI Search is a derived retrieval index. If the two drift, run:

```bash
python scripts/reconcile_search.py <document_id>
python scripts/reconcile_search.py <document_id> --repair
```

The repair path:
1. Deletes stale Azure AI Search documents that no longer have Postgres chunks.
2. Marks missing Postgres chunks as unindexed.
3. Re-runs the embed pipeline for those chunks.
