import uuid

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)
from azure.search.documents.models import VectorizedQuery

from app.chat.types import RetrievedChunk
from app.config import settings
from app.db.models import Chunk

ABSTAIN_SCORE = 0.0


def get_search_index_client() -> SearchIndexClient:
    if not settings.azure_search_configured:
        raise ValueError("azure_search_not_configured")
    return SearchIndexClient(
        endpoint=settings.azure_search_endpoint,
        credential=AzureKeyCredential(settings.azure_search_api_key),
    )


def get_search_client() -> SearchClient:
    if not settings.azure_search_configured:
        raise ValueError("azure_search_not_configured")
    return SearchClient(
        endpoint=settings.azure_search_endpoint,
        index_name=settings.azure_search_index_name,
        credential=AzureKeyCredential(settings.azure_search_api_key),
    )


def ensure_search_index() -> None:
    index_client = get_search_index_client()
    index_name = settings.azure_search_index_name

    try:
        index_client.get_index(index_name)
        return
    except Exception:  # noqa: BLE001
        pass

    vector_search = VectorSearch(
        algorithms=[
            HnswAlgorithmConfiguration(
                name="hk-hnsw",
                kind="hnsw",
                parameters={
                    "m": 4,
                    "efConstruction": 400,
                    "efSearch": 500,
                    "metric": "cosine",
                },
            )
        ],
        profiles=[
            VectorSearchProfile(
                name=settings.azure_search_vector_profile,
                algorithm_configuration_name="hk-hnsw",
            )
        ],
    )

    semantic_search = SemanticSearch(
        configurations=[
            SemanticConfiguration(
                name=settings.azure_search_semantic_config,
                prioritized_fields=SemanticPrioritizedFields(
                    title_field=SemanticField(field_name="document_title"),
                    content_fields=[SemanticField(field_name="content")],
                    keywords_fields=[SemanticField(field_name="issuer")],
                ),
            )
        ]
    )

    index = SearchIndex(
        name=index_name,
        fields=[
            SimpleField(name="chunk_id", type=SearchFieldDataType.String, key=True, filterable=True),
            SimpleField(name="document_id", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="content", type=SearchFieldDataType.String),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=settings.embedding_dimensions,
                vector_search_profile_name=settings.azure_search_vector_profile,
            ),
            SimpleField(name="chunk_index", type=SearchFieldDataType.Int32, filterable=True, sortable=True),
            SearchableField(name="issuer", type=SearchFieldDataType.String, filterable=True, facetable=True),
            SearchableField(name="document_title", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="source_doc_id", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="section", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="page_start", type=SearchFieldDataType.Int32, filterable=True, sortable=True),
            SimpleField(name="page_end", type=SearchFieldDataType.Int32, filterable=True, sortable=True),
        ],
        vector_search=vector_search,
        semantic_search=semantic_search,
    )
    index_client.create_or_update_index(index)


def chunk_to_search_document(chunk: Chunk, vector: list[float]) -> dict:
    metadata = chunk.metadata_json or {}
    return {
        "chunk_id": str(chunk.id),
        "document_id": str(chunk.document_id),
        "chunk_index": chunk.chunk_index,
        "content": chunk.content,
        "content_vector": vector,
        "issuer": metadata.get("issuer"),
        "document_title": metadata.get("document_title"),
        "source_doc_id": metadata.get("source_doc_id"),
        "section": metadata.get("section"),
        "page_start": metadata.get("page_start"),
        "page_end": metadata.get("page_end"),
    }


def index_chunk_documents(documents: list[dict]) -> None:
    if not documents:
        return
    ensure_search_index()
    client = get_search_client()
    client.merge_or_upload_documents(documents)


def delete_chunks_for_document(document_id: str) -> None:
    if not settings.azure_search_configured:
        return
    client = get_search_client()
    results = client.search(
        search_text="*",
        filter=f"document_id eq '{_escape_odata_string(document_id)}'",
        select=["chunk_id"],
    )
    actions = [{"chunk_id": item["chunk_id"]} for item in results]
    if actions:
        client.delete_documents(actions)


def list_indexed_chunk_ids_for_document(document_id: str) -> set[str]:
    if not settings.azure_search_configured:
        raise ValueError("azure_search_not_configured")
    client = get_search_client()
    results = client.search(
        search_text="*",
        filter=f"document_id eq '{_escape_odata_string(document_id)}'",
        select=["chunk_id"],
    )
    return {str(item["chunk_id"]) for item in results}


def delete_chunk_documents(chunk_ids: list[str]) -> None:
    if not chunk_ids:
        return
    client = get_search_client()
    client.delete_documents([{"chunk_id": chunk_id} for chunk_id in chunk_ids])


def hybrid_search(
    *,
    question: str,
    query_vector: list[float],
    top_k: int,
    allowed_issuers: list[str] | None = None,
) -> list[RetrievedChunk]:
    ensure_search_index()
    client = get_search_client()
    issuer_filter = _build_issuer_filter(allowed_issuers)

    vector_query = VectorizedQuery(
        vector=query_vector,
        k_nearest_neighbors=top_k,
        fields="content_vector",
    )

    results = client.search(
        search_text=question,
        vector_queries=[vector_query],
        query_type="semantic",
        semantic_configuration_name=settings.azure_search_semantic_config,
        filter=issuer_filter,
        top=top_k,
    )

    matches: list[RetrievedChunk] = []
    for item in results:
        reranker_score = float(item.get("@search.reranker_score") or ABSTAIN_SCORE)
        metadata = {
            "issuer": item.get("issuer"),
            "document_title": item.get("document_title"),
            "source_doc_id": item.get("source_doc_id"),
            "section": item.get("section"),
            "page_start": item.get("page_start"),
            "page_end": item.get("page_end"),
        }
        matches.append(
            RetrievedChunk(
                chunk_id=uuid.UUID(str(item["chunk_id"])),
                document_id=uuid.UUID(str(item["document_id"])),
                chunk_index=int(item["chunk_index"]),
                content=item["content"],
                metadata=metadata,
                distance=max(0.0, 4.0 - reranker_score),
                reranker_score=reranker_score,
            )
        )
    return matches


def _build_issuer_filter(allowed_issuers: list[str] | None) -> str | None:
    if allowed_issuers is None:
        return None

    issuers = [issuer.strip().upper() for issuer in allowed_issuers if issuer.strip()]
    if not issuers:
        return "issuer eq '__NO_ALLOWED_ISSUERS__'"

    return " or ".join(f"issuer eq '{_escape_odata_string(issuer)}'" for issuer in issuers)


def _escape_odata_string(value: str) -> str:
    return value.replace("'", "''")


async def check_search() -> tuple[bool, str]:
    if not settings.azure_search_configured:
        return False, "azure_search_not_configured"
    try:
        client = get_search_index_client()
        client.get_index(settings.azure_search_index_name)
        return True, "ok"
    except Exception as exc:  # noqa: BLE001
        return False, f"search_error:{exc.__class__.__name__}"
