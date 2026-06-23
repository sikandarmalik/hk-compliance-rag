import redis.asyncio as redis
from sqlalchemy import text

from app.config import settings
from app.db.session import engine
from app.storage.s3 import check_s3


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


async def readiness_checks() -> dict[str, dict[str, str | bool]]:
    postgres_ok, postgres_detail = await check_postgres()
    redis_ok, redis_detail = await check_redis()
    s3_ok, s3_detail = await check_s3()

    checks = {
        "postgres": {"ok": postgres_ok, "detail": postgres_detail},
        "redis": {"ok": redis_ok, "detail": redis_detail},
        "s3": {"ok": s3_ok, "detail": s3_detail},
    }
    return checks
