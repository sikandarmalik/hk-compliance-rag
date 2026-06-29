from app.storage.s3 import build_processed_s3_key, build_raw_s3_key, parse_raw_s3_key, sha256_hex


def test_build_raw_s3_key_normalizes_issuer():
    assert build_raw_s3_key("HKMA", "GenAI-Guide-2024") == "raw/hkma/genai-guide-2024/source.pdf"


def test_build_processed_s3_key():
    assert (
        build_processed_s3_key("HKMA", "sample-doc", "chunks.json")
        == "processed/hkma/sample-doc/chunks.json"
    )


def test_parse_raw_s3_key():
    issuer, doc = parse_raw_s3_key("raw/hkma/sample-doc/source.pdf")
    assert issuer == "hkma"
    assert doc == "sample-doc"


def test_sha256_hex_is_deterministic():
    data = b"%PDF-1.4 test"
    assert sha256_hex(data) == sha256_hex(data)
    assert len(sha256_hex(data)) == 64
