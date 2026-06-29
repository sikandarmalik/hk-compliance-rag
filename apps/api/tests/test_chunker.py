from app.ingest.types import ParsedBlock
from app.ingest.chunker import chunk_blocks


def test_chunk_blocks_splits_long_text():
    blocks = [
        ParsedBlock(page=1, text="1. Introduction\n" + ("compliance " * 500)),
    ]
    drafts = chunk_blocks(
        blocks,
        issuer="HKMA",
        document_title="Test Circular",
        source_doc_id="test-doc",
        max_chars=500,
        overlap_chars=50,
    )
    assert len(drafts) > 1
    assert drafts[0].metadata_json["issuer"] == "HKMA"
    assert drafts[0].metadata_json["source_doc_id"] == "test-doc"


def test_chunk_blocks_preserves_clause_section():
    blocks = [ParsedBlock(page=2, text="2. Scope\nApplies to all authorized institutions.")]
    drafts = chunk_blocks(
        blocks,
        issuer="SFC",
        document_title="VAT P Guidelines",
        source_doc_id="sfc-vatp-guidelines-2023",
    )
    assert len(drafts) == 1
    assert drafts[0].metadata_json["page_start"] == 2
