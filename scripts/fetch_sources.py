#!/usr/bin/env python3
"""Download manifest PDFs on the host (HKMA/SFC SSL works outside Docker)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = REPO_ROOT / "data" / "manifests" / "sources.yaml"
DATA_ROOT = REPO_ROOT / "data"


def load_manifest(path: Path) -> list[dict]:
    """Parse the project's simple sources.yaml without a PyYAML dependency."""
    text = path.read_text(encoding="utf-8")
    sources: list[dict] = []
    current: dict[str, str] = {}

    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if line.strip() == "sources:":
            continue
        if re.match(r"^\s*-\s+id:\s*", line):
            if current:
                sources.append(current)
            current = {"id": line.split(":", 1)[1].strip()}
            continue
        match = re.match(r"^\s+(\w+):\s*(.+)$", line)
        if match and current is not None:
            key, value = match.group(1), match.group(2).strip()
            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            current[key] = value

    if current:
        sources.append(current)
    return sources


def is_pdf(data: bytes) -> bool:
    return data.startswith(b"%PDF")


def fetch_url(url: str, timeout: int) -> bytes:
    request = Request(url, headers={"User-Agent": "hk-compliance-rag-fetch/1.0"})
    with urlopen(request, timeout=timeout) as response:  # noqa: S310
        return response.read()


def resolve_output_path(source: dict) -> Path | None:
    local_path = source.get("local_path")
    if not local_path:
        return None
    return (DATA_ROOT / local_path).resolve()


def fetch_source(source: dict, *, force: bool, timeout: int) -> str:
    doc_id = source.get("id", "<unknown>")
    out_path = resolve_output_path(source)
    if out_path is None:
        return f"skip  {doc_id} (no local_path)"

    if out_path.is_file() and not force:
        if out_path.read_bytes()[:4] == b"%PDF":
            return f"skip  {doc_id} (exists)"
        print(f"warn  {doc_id} replacing non-PDF at {out_path.relative_to(REPO_ROOT)}")

    url = source.get("source_url") or source.get("url")
    if not url:
        return f"error {doc_id} (no source_url)"

    try:
        data = fetch_url(url, timeout)
    except URLError as exc:
        return f"error {doc_id}: {exc}"

    if not is_pdf(data):
        return f"error {doc_id} (response is not a PDF — use BRDR or /-/media/ direct links)"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    rel = out_path.relative_to(REPO_ROOT)
    return f"ok    {doc_id} -> {rel} ({len(data)} bytes)"


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch PDFs listed in sources.yaml")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--force", action="store_true", help="Re-download even if file exists")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()

    if not args.manifest.is_file():
        print(f"Manifest not found: {args.manifest}", file=sys.stderr)
        return 1

    sources = load_manifest(args.manifest)
    if not sources:
        print("No sources in manifest.")
        return 0

    errors = 0
    for source in sources:
        line = fetch_source(source, force=args.force, timeout=args.timeout)
        print(line)
        if line.startswith("error"):
            errors += 1

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
