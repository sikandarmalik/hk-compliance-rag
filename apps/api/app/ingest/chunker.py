import re
from dataclasses import dataclass, field

from app.config import settings
from app.ingest.types import ParsedBlock

_HEADING_RE = re.compile(r"^(#{1,4}\s+|\d+(?:\.\d+)*\.?\s+)", re.MULTILINE)
_CLAUSE_RE = re.compile(r"^(\d+(?:\.\d+)*\.?\s+)", re.MULTILINE)


@dataclass
class ChunkDraft:
    chunk_index: int
    content: str
    metadata_json: dict = field(default_factory=dict)


def _split_sections(text: str) -> list[str]:
    lines = text.splitlines()
    sections: list[str] = []
    current: list[str] = []

    for line in lines:
        if _CLAUSE_RE.match(line) or line.startswith("#"):
            if current:
                sections.append("\n".join(current).strip())
                current = []
        current.append(line)

    if current:
        sections.append("\n".join(current).strip())

    merged = [s for s in sections if s]
    if not merged:
        return [text.strip()] if text.strip() else []
    return merged


def _split_long_section(section: str, max_chars: int, overlap: int) -> list[str]:
    if len(section) <= max_chars:
        return [section]

    parts: list[str] = []
    start = 0
    while start < len(section):
        end = min(start + max_chars, len(section))
        parts.append(section[start:end].strip())
        if end >= len(section):
            break
        start = max(end - overlap, start + 1)
    return [p for p in parts if p]


def chunk_blocks(
    blocks: list[ParsedBlock],
    *,
    issuer: str,
    document_title: str,
    source_doc_id: str,
    max_chars: int | None = None,
    overlap_chars: int | None = None,
) -> list[ChunkDraft]:
    max_chars = max_chars or settings.ingest_chunk_max_chars
    overlap_chars = overlap_chars or settings.ingest_chunk_overlap_chars

    drafts: list[ChunkDraft] = []
    chunk_index = 0

    for block in blocks:
        sections = _split_sections(block.text)
        for section in sections:
            for piece in _split_long_section(section, max_chars, overlap_chars):
                heading_match = _HEADING_RE.match(piece)
                section_title = piece.splitlines()[0][:200] if piece else None
                if heading_match:
                    section_title = piece[heading_match.end() :].splitlines()[0][:200]

                drafts.append(
                    ChunkDraft(
                        chunk_index=chunk_index,
                        content=piece,
                        metadata_json={
                            "page_start": block.page,
                            "page_end": block.page,
                            "section": section_title,
                            "block_type": block.block_type,
                            "issuer": issuer.upper(),
                            "document_title": document_title,
                            "source_doc_id": source_doc_id,
                        },
                    )
                )
                chunk_index += 1

    return drafts
