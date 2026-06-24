from app.storage.s3 import build_raw_s3_key, sha256_hex


def test_build_raw_s3_key_normalizes_issuer():
    assert build_raw_s3_key("HKMA", "GenAI-Guide-2024") == "raw/hkma/genai-guide-2024/source.pdf"


def test_sha256_hex_is_deterministic():
    data = b"%PDF-1.4 test"
    assert sha256_hex(data) == sha256_hex(data)
    assert len(sha256_hex(data)) == 64
