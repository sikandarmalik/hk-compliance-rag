# Data Sources

Public regulatory documents used in the HK Compliance RAG corpus.

## Policy

- Only **public** HKMA and SFC documents are indexed in the MVP.
- Source URLs and retrieval dates are recorded here for auditability.
- Internal or licensed materials are out of scope (see `PRODUCTION_GAPS.md`).

## Manifest

Canonical registry: `data/manifests/sources.yaml`

Seeding:

```bash
# From repo root (Docker API running)
docker exec hk-rag-api python scripts/seed_documents.py

# Dry run
docker exec hk-rag-api python scripts/seed_documents.py --dry-run
```

## Current corpus

| ID | Issuer | Title | Language |
|----|--------|-------|----------|
| hkma-sample-notice | HKMA | Sample Regulatory Notice (local dev PDF) | en |
| hkma-genai-consumer-protection-2024 | HKMA | Consumer Protection in respect of Use of Generative AI | en |
| sfc-crypto-guidance-2023 | SFC | Guidance on Virtual Asset Trading Platform Operators | en |

Remote URL entries are optional; seed skips failures and uses `local_path` when present.

## Licenses

Documents are published by HKMA and SFC for public information purposes. This project indexes them for non-commercial research and portfolio demonstration. Not legal advice.
