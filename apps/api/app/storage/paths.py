import hashlib


def build_raw_blob_key(issuer: str, doc_id: str) -> str:
    issuer_slug = issuer.strip().lower()
    doc_slug = doc_id.strip().lower()
    return f"raw/{issuer_slug}/{doc_slug}/source.pdf"


def build_processed_blob_key(issuer: str, doc_id: str, artifact: str) -> str:
    issuer_slug = issuer.strip().lower()
    doc_slug = doc_id.strip().lower()
    return f"processed/{issuer_slug}/{doc_slug}/{artifact}"


def parse_raw_blob_key(blob_key: str) -> tuple[str, str]:
    """Return (issuer_slug, doc_slug) from raw/{issuer}/{doc}/source.pdf."""
    parts = blob_key.split("/")
    if len(parts) < 4 or parts[0] != "raw" or parts[-1] != "source.pdf":
        raise ValueError(f"invalid raw blob_key: {blob_key}")
    return parts[1], parts[2]


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# Backward-compatible aliases while DB column remains s3_key.
build_raw_s3_key = build_raw_blob_key
build_processed_s3_key = build_processed_blob_key
parse_raw_s3_key = parse_raw_blob_key
