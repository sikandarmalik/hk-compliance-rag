import io
import tempfile
from pathlib import Path

import pdfplumber
import pymupdf4llm

from app.ingest.errors import IngestError
from app.ingest.types import ParsedBlock


def _table_blocks(pdf_bytes: bytes) -> list[ParsedBlock]:
    blocks: list[ParsedBlock] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page_index, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables() or []
            for table_index, table in enumerate(tables):
                if not table:
                    continue
                rows = [" | ".join(cell or "" for cell in row) for row in table if row]
                if not rows:
                    continue
                blocks.append(
                    ParsedBlock(
                        page=page_index,
                        text="\n".join(rows),
                        block_type="table",
                        metadata={"table_index": table_index},
                    )
                )
    return blocks


def parse_pdf(pdf_bytes: bytes) -> list[ParsedBlock]:
    if not pdf_bytes.startswith(b"%PDF"):
        raise IngestError("parse", "pdf_corrupt", "file is not a valid PDF", retryable=False)

    blocks: list[ParsedBlock] = []

    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        tmp.write(pdf_bytes)
        tmp.flush()
        path = Path(tmp.name)

        try:
            page_chunks = pymupdf4llm.to_markdown(str(path), page_chunks=True)
        except Exception as exc:  # noqa: BLE001
            raise IngestError("parse", "pdf_corrupt", str(exc), retryable=False) from exc

        if isinstance(page_chunks, str):
            text = page_chunks.strip()
            if text:
                blocks.append(ParsedBlock(page=1, text=text, block_type="markdown"))
        else:
            for index, chunk in enumerate(page_chunks, start=1):
                if isinstance(chunk, dict):
                    text = (chunk.get("text") or "").strip()
                    meta = chunk.get("metadata") or {}
                    page = int(meta.get("page", index))
                else:
                    text = str(chunk).strip()
                    page = index
                if text:
                    blocks.append(ParsedBlock(page=page, text=text, block_type="markdown"))

    blocks.extend(_table_blocks(pdf_bytes))

    if not blocks:
        raise IngestError("parse", "empty_extract", "no text extracted from PDF", retryable=False)

    return blocks
