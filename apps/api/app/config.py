from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "hk-compliance-rag-api"

    database_url: str = "postgresql+asyncpg://hkrag:hkrag_dev@localhost:5432/hkrag"
    redis_url: str = "redis://localhost:6379/0"

    s3_endpoint_url: str = "http://localhost:9000"
    s3_public_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "hk-compliance-rag"
    s3_region: str = "us-east-1"
    s3_presign_expiry_seconds: int = 900

    ingest_min_extract_chars: int = 200
    ingest_chunk_max_chars: int = 4000
    ingest_chunk_overlap_chars: int = 200
    ingest_arq_max_tries: int = 3

    openai_api_key: str | None = None
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    embed_batch_size: int = 64
    embed_auto_enqueue: bool = True


settings = Settings()
