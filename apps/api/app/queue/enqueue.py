import uuid

from arq import create_pool
from arq.connections import ArqRedis

from app.queue.redis_settings import redis_settings

_pool: ArqRedis | None = None


async def get_arq_pool() -> ArqRedis:
    global _pool
    if _pool is None:
        _pool = await create_pool(redis_settings())
    return _pool


async def close_arq_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def enqueue_ingest(*, document_id: uuid.UUID, job_id: uuid.UUID) -> None:
    pool = await get_arq_pool()
    await pool.enqueue_job(
        "ingest_document",
        str(document_id),
        str(job_id),
    )


async def enqueue_embed(*, document_id: uuid.UUID) -> None:
    pool = await get_arq_pool()
    await pool.enqueue_job("embed_document", str(document_id))
