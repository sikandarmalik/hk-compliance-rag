from dataclasses import dataclass


@dataclass(frozen=True)
class IngestError(Exception):
    stage: str
    code: str
    message: str
    retryable: bool = False

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


TRANSIENT_ERROR_CODES = frozenset(
    {
        "s3_timeout",
        "s3_unavailable",
        "db_transient",
        "redis_unavailable",
        "embed_rate_limit",
        "embed_api_unavailable",
    }
)

PERMANENT_ERROR_CODES = frozenset(
    {
        "pdf_corrupt",
        "empty_extract",
        "parse_low_quality",
        "unsupported_encryption",
        "document_not_found",
        "embed_api_key_missing",
        "embed_api_error",
        "embed_dimension_mismatch",
    }
)
