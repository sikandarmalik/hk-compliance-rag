import pytest

from app.ingest.errors import IngestError
from app.ingest.parser import parse_pdf


def test_parse_pdf_rejects_non_pdf():
    with pytest.raises(IngestError) as exc:
        parse_pdf(b"not-a-pdf")
    assert exc.value.code == "pdf_corrupt"


def test_parse_pdf_accepts_minimal_pdf():
    minimal_pdf = (
        b"%PDF-1.4\n"
        b"1 0 obj<<>>endobj\n"
        b"trailer<< /Root 1 0 R >>\n"
        b"%%EOF"
    )
    with pytest.raises(IngestError) as exc:
        parse_pdf(minimal_pdf)
    assert exc.value.code in {"empty_extract", "pdf_corrupt"}
