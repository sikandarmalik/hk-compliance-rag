from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "hk-compliance-rag-api"

    database_url: str = "postgresql+asyncpg://hkrag:hkrag_dev@localhost:5432/hkrag"
    redis_url: str = "redis://localhost:6379/0"

    # Azure Blob Storage
    azure_storage_connection_string: str | None = None
    azure_storage_account_name: str = "devstoreaccount1"
    azure_storage_account_key: str | None = None
    azure_blob_container: str = "hk-compliance-rag"
    azure_blob_endpoint: str | None = "http://127.0.0.1:10000/devstoreaccount1"
    azure_blob_public_endpoint: str | None = "http://127.0.0.1:10000/devstoreaccount1"
    azure_sas_expiry_seconds: int = 900

    ingest_min_extract_chars: int = 200
    ingest_chunk_max_chars: int = 4000
    ingest_chunk_overlap_chars: int = 200
    ingest_arq_max_tries: int = 3

    # Azure OpenAI
    azure_openai_endpoint: str | None = None
    azure_openai_api_key: str | None = None
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_chat_deployment: str = "gpt-4o-mini"
    embedding_dimensions: int = 1536
    embed_batch_size: int = 64
    embed_auto_enqueue: bool = True

    # Azure AI Search
    azure_search_endpoint: str | None = None
    azure_search_api_key: str | None = None
    azure_search_index_name: str = "hk-compliance-chunks"
    azure_search_semantic_config: str = "hk-compliance-semantic"
    azure_search_vector_profile: str = "hk-vector-profile"

    # Azure Content Safety
    azure_content_safety_endpoint: str | None = None
    azure_content_safety_api_key: str | None = None
    azure_content_safety_enabled: bool = True

    # Chat / retrieval
    chat_temperature: float = 0.0
    chat_default_top_k: int = 5
    chat_max_top_k: int = 10
    chat_max_context_chars: int = 12000
    chat_abstain_min_reranker_score: float = 1.5
    chat_abstain_on_content_safety: bool = True

    @property
    def azure_openai_configured(self) -> bool:
        return bool(self.azure_openai_endpoint and self.azure_openai_api_key)

    @property
    def azure_search_configured(self) -> bool:
        return bool(self.azure_search_endpoint and self.azure_search_api_key)

    @property
    def azure_content_safety_configured(self) -> bool:
        return bool(self.azure_content_safety_endpoint and self.azure_content_safety_api_key)

    @property
    def is_development(self) -> bool:
        return self.app_env.lower() in {"development", "dev", "local", "test"}

    @property
    def content_safety_required(self) -> bool:
        return self.chat_abstain_on_content_safety and not self.is_development


settings = Settings()
