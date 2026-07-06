#!/usr/bin/env python3
"""Seed documents from data/manifests/sources.yaml into Azure Blob + Postgres."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

import yaml
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Allow running as `python scripts/seed_documents.py` from apps/api
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.db.models import DocumentStatus
from app.db.repository import DocumentRepository
from app.services.embed import EmbedScheduleError, schedule_document_embed
from app.services.ingest import IngestScheduleError, schedule_document_ingest
from app.storage.blob import build_raw_blob_key, sha256_hex, upload_bytes

DEFAULT_MANIFEST = Path(os.environ.get("MANIFEST_PATH", "/data/manifests/sources.yaml"))
DEFAULT_REPO_ROOT = Path(os.environ.get("REPO_ROOT", "/data"))


def _fallback_manifest() -> Path:
    local = Path(__file__).resolve().parents[3] / "data" / "manifests" / "sources.yaml"
    return local


def load_manifest(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    sources = payload.get("sources") or []
    if not isinstance(sources, list):
        raise ValueError("sources must be a list")
    return sources


def resolve_pdf_bytes(source: dict, repo_root: Path) -> bytes:
    local_path = source.get("local_path")
    if local_path:
        file_path = (repo_root / local_path).resolve()
        if file_path.is_file():
            return file_path.read_bytes()

    url = source.get("url")
    if not url:
        raise ValueError(f"No local_path or url for source {source.get('id')}")

    request = Request(url, headers={"User-Agent": "hk-compliance-rag-seed/1.0"})
    with urlopen(request, timeout=60) as response:  # noqa: S310
        data = response.read()
    if not data.startswith(b"%PDF"):
        raise ValueError(f"Downloaded file is not a PDF for source {source.get('id')}")
    return data


async def seed(manifest_path: Path, repo_root: Path, dry_run: bool, ingest: bool, embed: bool) -> int:
    sources = load_manifest(manifest_path)
    if not sources:
        print("No sources in manifest.")
        return 0

    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    created = 0
    async with session_factory() as session:
        repo = DocumentRepository(session)
        for source in sources:
            doc_id = source["id"]
            issuer = source["issuer"]
            title = source["title"]
            language = source.get("language", "en")
            blob_key = build_raw_blob_key(issuer, doc_id)

            existing = await repo.get_by_s3_key(blob_key)
            try:
                pdf_bytes = resolve_pdf_bytes(source, repo_root)
            except Exception as exc:  # noqa: BLE001
                print(f"error {doc_id}: {exc}")
                continue
            checksum = sha256_hex(pdf_bytes)

            if existing is not None:
                if existing.checksum == checksum:
                    print(f"skip  {doc_id} (unchanged)")
                    continue
                print(f"warn  {doc_id} exists with different checksum — skipping")
                continue

            if dry_run:
                print(f"dry   {doc_id} -> {blob_key} ({len(pdf_bytes)} bytes)")
                created += 1
                continue

            upload_bytes(key=blob_key, data=pdf_bytes)
            await repo.create(
                s3_key=blob_key,
                issuer=issuer,
                title=title,
                language=language,
                checksum=checksum,
                doc_id=uuid.uuid5(uuid.NAMESPACE_URL, f"hk-compliance-rag:{doc_id}"),
            )
            print(f"seed  {doc_id} -> {blob_key}")
            created += 1

    if ingest and not dry_run:
        scheduled = await _ingest_pending(session_factory)
        print(f"Ingest scheduled for {scheduled} pending document(s).")

    if embed and not dry_run:
        embedded = await _embed_indexed(session_factory)
        print(f"Embed scheduled for {embedded} indexed document(s).")

    if (ingest or embed) and not dry_run:
        from app.queue.enqueue import close_arq_pool

        await close_arq_pool()

    await engine.dispose()
    return created


async def _ingest_pending(session_factory) -> int:
    scheduled = 0
    async with session_factory() as session:
        repo = DocumentRepository(session)
        pending, _ = await repo.list_documents(status=DocumentStatus.PENDING, limit=500)
        for document in pending:
            try:
                await schedule_document_ingest(session, document.id)
                print(f"ingest queued {document.s3_key}")
                scheduled += 1
            except IngestScheduleError as exc:
                print(f"ingest skip {document.s3_key}: {exc.code}")
    return scheduled


async def _embed_indexed(session_factory) -> int:
    scheduled = 0
    async with session_factory() as session:
        repo = DocumentRepository(session)
        indexed, _ = await repo.list_documents(status=DocumentStatus.INDEXED, limit=500)
        for document in indexed:
            try:
                await schedule_document_embed(session, document.id)
                print(f"embed queued {document.s3_key}")
                scheduled += 1
            except EmbedScheduleError as exc:
                print(f"embed skip {document.s3_key}: {exc.code}")
    return scheduled


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed documents from manifest")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--ingest",
        action="store_true",
        help="Queue ingest jobs for all pending documents after seeding",
    )
    parser.add_argument(
        "--embed",
        action="store_true",
        help="Queue embed jobs for indexed documents with missing embeddings",
    )
    args = parser.parse_args()

    manifest_path = args.manifest or DEFAULT_MANIFEST
    if not manifest_path.is_file():
        manifest_path = _fallback_manifest()

    repo_root = args.repo_root or DEFAULT_REPO_ROOT
    if not repo_root.is_dir() and _fallback_manifest().parent.parent.is_dir():
        repo_root = _fallback_manifest().parent.parent

    if not manifest_path.is_file():
        raise SystemExit(f"Manifest not found: {manifest_path}")

    count = asyncio.run(seed(manifest_path, repo_root, args.dry_run, args.ingest, args.embed))
    print(f"Done. created={count}")


if __name__ == "__main__":
    main()
