from openai import APIConnectionError, APIStatusError, AsyncAzureOpenAI, RateLimitError

from app.chat.errors import ChatError
from app.config import settings


def _client() -> AsyncAzureOpenAI:
    if not settings.azure_openai_configured:
        raise ChatError(
            "chat_api_key_missing",
            "Azure OpenAI is not configured",
            retryable=False,
        )
    return AsyncAzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_api_version,
    )


async def generate_answer(messages: list[dict[str, str]]) -> str:
    client = _client()
    try:
        response = await client.chat.completions.create(
            model=settings.azure_openai_chat_deployment,
            messages=messages,
            temperature=settings.chat_temperature,
        )
    except RateLimitError as exc:
        raise ChatError("chat_rate_limit", str(exc), retryable=True) from exc
    except APIConnectionError as exc:
        raise ChatError("chat_api_unavailable", str(exc), retryable=True) from exc
    except APIStatusError as exc:
        code = "chat_rate_limit" if exc.status_code == 429 else "chat_api_error"
        retryable = exc.status_code in {429, 500, 502, 503, 504}
        raise ChatError(code, str(exc), retryable=retryable) from exc
    except Exception as exc:  # noqa: BLE001
        raise ChatError("chat_api_error", str(exc), retryable=False) from exc

    if not response.choices:
        raise ChatError(
            "chat_empty_response",
            "chat provider returned no choices",
            retryable=False,
        )

    content = response.choices[0].message.content
    if not content:
        raise ChatError(
            "chat_empty_response",
            "chat provider returned an empty response",
            retryable=False,
        )
    return content
