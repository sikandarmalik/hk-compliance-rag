from arq.connections import RedisSettings

from app.config import settings
from app.queue.redis_settings import redis_settings
from app.worker.tasks.embed import embed_document
from app.worker.tasks.ingest import ingest_document


class WorkerSettings:
    functions = [ingest_document, embed_document]
    redis_settings: RedisSettings = redis_settings()
    max_tries = settings.ingest_arq_max_tries
    job_timeout = 600
