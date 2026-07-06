import redis.asyncio as redis
from sqlalchemy import text

from app.config import settings
from app.db.session import engine
from app.llm.content_safety import check_content_safety
from app.search.client import check_search
from app.storage.blob import check_blob_storage


async def check_postgres() -> tuple[bool, str]:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True, "ok"
    except Exception as exc:  # noqa: BLE001
        return False, f"postgres_error:{exc.__class__.__name__}"


async def check_redis() -> tuple[bool, str]:
    client = redis.from_url(settings.redis_url, decode_responses=True)
    try:
        pong = await client.ping()
        if pong:
            return True, "ok"
        return False, "redis_no_pong"
    except Exception as exc:  # noqa: BLE001
        return False, f"redis_error:{exc.__class__.__name__}"
    finally:
        await client.aclose()


async def check_azure_openai() -> tuple[bool, str]:
    if settings.azure_openai_configured:
        return True, "ok"
    return False, "azure_openai_not_configured"


async def readiness_checks() -> dict[str, dict[str, str | bool]]:
    postgres_ok, postgres_detail = await check_postgres()
    redis_ok, redis_detail = await check_redis()
    blob_ok, blob_detail = await check_blob_storage()
    search_ok, search_detail = await check_search()
    openai_ok, openai_detail = await check_azure_openai()
    safety_ok, safety_detail = await check_content_safety()

    checks = {
        "postgres": {"ok": postgres_ok, "detail": postgres_detail},
        "redis": {"ok": redis_ok, "detail": redis_detail},
        "blob_storage": {"ok": blob_ok, "detail": blob_detail},
        "azure_search": {"ok": search_ok, "detail": search_detail},
        "azure_openai": {"ok": openai_ok, "detail": openai_detail},
        "content_safety": {"ok": safety_ok, "detail": safety_detail},
    }
    return checks
