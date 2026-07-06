from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.queue.enqueue import close_arq_pool
from app.routes.health import router as health_router

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("api_starting", app_name=settings.app_name, env=settings.app_env)
    yield
    await close_arq_pool()
    logger.info("api_stopping", app_name=settings.app_name)


def create_app() -> FastAPI:
    app = FastAPI(
        title="HK Compliance RAG API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.app_env == "development" else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    from app.routes.chat import router as chat_router
    from app.routes.documents import router as documents_router
    from app.routes.ingest import router as ingest_router

    app.include_router(chat_router)
    app.include_router(documents_router)
    app.include_router(ingest_router)
    return app


app = create_app()
