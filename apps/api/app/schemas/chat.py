from uuid import UUID

from pydantic import BaseModel, Field

from app.config import settings


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    top_k: int = Field(default=settings.chat_default_top_k, ge=1, le=settings.chat_max_top_k)
    persona: str | None = Field(default=None, max_length=64)
    allowed_issuers: list[str] | None = Field(default=None, max_length=10)


class Citation(BaseModel):
    chunk_id: UUID
    document_id: UUID
    chunk_index: int
    issuer: str | None
    document_title: str | None
    source_doc_id: str | None
    page_start: int | None
    page_end: int | None
    section: str | None
    score: float


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    retrieved_chunk_count: int
    prompt_version: str
    outcome: str
    abstain_reason: str | None = None
    safety_category: str | None = None
