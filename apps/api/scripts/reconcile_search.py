#!/usr/bin/env python3
"""Check or repair Azure AI Search drift for a document."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from dataclasses import asdict
from pathlib import Path

# Allow running as `python scripts/reconcile_search.py` from apps/api.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.embed.pipeline import reconcile_document_search_index


async def _run(document_id: uuid.UUID, repair: bool) -> None:
    report = await reconcile_document_search_index(document_id=document_id, repair=repair)
    payload = asdict(report) | {"document_id": str(report.document_id), "in_sync": report.in_sync}
    print(json.dumps(payload, indent=2, sort_keys=True))


def main() -> None:
    parser = argparse.ArgumentParser(description="Reconcile Postgres chunks with Azure AI Search")
    parser.add_argument("document_id", type=uuid.UUID)
    parser.add_argument("--repair", action="store_true", help="Delete stale Search docs and reindex missing chunks")
    args = parser.parse_args()
    asyncio.run(_run(args.document_id, args.repair))


if __name__ == "__main__":
    main()
