from openai import APIConnectionError, APIStatusError, AsyncAzureOpenAI, RateLimitError

from app.config import settings
from app.ingest.errors import IngestError


def _client() -> AsyncAzureOpenAI:
    if not settings.azure_openai_configured:
        raise IngestError(
            "embed",
            "embed_api_key_missing",
            "Azure OpenAI is not configured",
            retryable=False,
        )
    return AsyncAzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_api_version,
    )


async def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []

    client = _client()
    try:
        response = await client.embeddings.create(
            model=settings.azure_openai_embedding_deployment,
            input=texts,
            dimensions=settings.embedding_dimensions,
        )
    except RateLimitError as exc:
        raise IngestError("embed", "embed_rate_limit", str(exc), retryable=True) from exc
    except APIConnectionError as exc:
        raise IngestError("embed", "embed_api_unavailable", str(exc), retryable=True) from exc
    except APIStatusError as exc:
        code = "embed_rate_limit" if exc.status_code == 429 else "embed_api_error"
        retryable = exc.status_code in {429, 500, 502, 503, 504}
        raise IngestError("embed", code, str(exc), retryable=retryable) from exc
    except Exception as exc:  # noqa: BLE001
        raise IngestError("embed", "embed_api_error", str(exc), retryable=False) from exc

    ordered = sorted(response.data, key=lambda item: item.index)
    vectors = [item.embedding for item in ordered]
    if len(vectors) != len(texts):
        raise IngestError(
            "embed",
            "embed_api_error",
            "embedding response count mismatch",
            retryable=False,
        )
    for vector in vectors:
        if len(vector) != settings.embedding_dimensions:
            raise IngestError(
                "embed",
                "embed_dimension_mismatch",
                f"expected {settings.embedding_dimensions} dimensions, got {len(vector)}",
                retryable=False,
            )
    return vectors
