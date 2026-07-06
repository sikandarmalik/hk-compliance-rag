# Data Sources

Public regulatory documents used in the HK Compliance RAG corpus.

## Policy

- Only **public** HKMA and SFC documents are indexed in the MVP.
- Source URLs and retrieval dates are recorded here for auditability.
- Internal or licensed materials are out of scope (see `PRODUCTION_GAPS.md`).

## Manifest

Canonical registry: `data/manifests/sources.yaml`

### Fetch PDFs (host)

HKMA BRDR and some SFC pages return HTML when fetched from inside Docker. Download on your Mac first:

```bash
# From hk-compliance-rag/
python3 scripts/fetch_sources.py

# Re-download everything
python3 scripts/fetch_sources.py --force
```

### Seed into Azure Blob + Postgres

```bash
# Docker API running (pnpm hk-rag:up from monorepo root)
docker exec hk-rag-api python scripts/seed_documents.py

# Dry run
docker exec hk-rag-api python scripts/seed_documents.py --dry-run
```

## Current corpus

Retrieved: **2026-06-24**

| ID | Issuer | Title | Local path |
|----|--------|-------|------------|
| hkma-genai-sandbox-2024 | HKMA | Generative Artificial Intelligence Sandbox | `data/raw/hkma/hkma-genai-sandbox-2024.pdf` |
| hkma-tm-systems-ai-2024 | HKMA | TM-E-1 Risk Management of Artificial Intelligence | `data/raw/hkma/hkma-tm-systems-ai-2024.pdf` |
| hkma-genai-consumer-protection-2024 | HKMA | Consumer Protection in respect of Use of Generative Artificial Intelligence | `data/raw/hkma/hkma-genai-consumer-protection-2024.pdf` |
| hkma-bdai-consumer-protection-2019 | HKMA | Consumer Protection in respect of Use of Big Data Analytics and Artificial Intelligence | `data/raw/hkma/hkma-bdai-consumer-protection-2019.pdf` |
| sfc-vatp-guidelines-2023 | SFC | Guidelines for Virtual Asset Trading Platform Operators | `data/raw/sfc/sfc-vatp-guidelines-2023.pdf` |
| sfc-vatp-licensing-handbook-2023 | SFC | Licensing Handbook for Virtual Asset Trading Platform Operators | `data/raw/sfc/sfc-vatp-licensing-handbook-2023.pdf` |

All entries use `local_path` in the manifest. `source_url` is metadata for provenance and `fetch_sources.py`.

### Notes

- **HKMA GenAI research paper** (`GenAI_research_paper.pdf` on hkma.gov.hk) currently serves HTML to automated clients; omitted until a stable PDF endpoint is found.
- **SFC circular API** (`apps.sfc.hk/.../openFile`) returns HTML; use direct `/-/media/` PDF links instead.

## Licenses

Documents are published by HKMA and SFC for public information purposes. This project indexes them for non-commercial research and portfolio demonstration. Not legal advice.
