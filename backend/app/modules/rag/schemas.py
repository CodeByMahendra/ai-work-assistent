from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UsageInfo


class KnowledgeDocumentOut(BaseModel):
    """Metadata for a document indexed into the RAG vector database."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    filename: str
    content_type: str
    file_size_bytes: int
    chunk_count: int
    embedding_model: str
    created_at: datetime


class RagIngestResponse(BaseModel):
    """Response returned after ingesting and indexing a document."""

    success: bool = Field(default=True)
    document: KnowledgeDocumentOut
    vector_store_mode: str = Field(..., description="'qdrant_local' or 'qdrant_cloud'")
    message: str


class RagDocumentListResponse(BaseModel):
    """Response payload for GET /api/v1/rag/documents."""

    success: bool = Field(default=True)
    count: int
    vector_store_mode: str
    documents: list[KnowledgeDocumentOut]


class RagDeleteResponse(BaseModel):
    """Response payload for DELETE /api/v1/rag/documents/{document_id}."""

    success: bool = Field(default=True)
    deleted_document_id: str
    message: str


class RagQueryRequest(BaseModel):
    """Request payload for POST /api/v1/rag/query."""

    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)
    document_ids: list[str] | None = Field(
        default=None,
        description="Optional list of document IDs to restrict retrieval to.",
    )
    model: str | None = Field(default=None)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)

    @field_validator("question")
    @classmethod
    def validate_question_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Question cannot be empty or whitespace.")
        return stripped


class RagSourceCitation(BaseModel):
    """A retrieved chunk used as grounding context for the generated RAG answer."""

    document_id: str
    filename: str
    chunk_index: int
    page: int | None = None
    score: float
    excerpt: str


class RagQueryResponse(BaseModel):
    """Response payload for POST /api/v1/rag/query."""

    success: bool = Field(default=True)
    question: str
    answer: str
    sources: list[RagSourceCitation] = Field(default_factory=list)
    retrieved_chunks: int
    model: str
    embedding_model: str
    vector_store_mode: str
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False
