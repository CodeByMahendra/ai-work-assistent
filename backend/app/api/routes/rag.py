from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, get_auth_context, require_modify_authorization
from app.config import Settings, get_settings
from app.db.session import get_db
from app.modules.rag.schemas import (
    RagDeleteResponse,
    RagDocumentListResponse,
    RagIngestResponse,
    RagQueryRequest,
    RagQueryResponse,
)
from app.modules.rag.service import RagService
from app.modules.rag.vector_store import QdrantVectorStore, get_vector_store
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/rag", tags=["RAG Knowledge Base"])


def get_rag_vector_store(
    settings: Settings = Depends(get_settings),
) -> QdrantVectorStore:
    return get_vector_store(settings)


def get_rag_service(
    db: Session = Depends(get_db),
    vector_store: QdrantVectorStore = Depends(get_rag_vector_store),
    settings: Settings = Depends(get_settings),
) -> RagService:
    return RagService(
        db=db,
        vector_store=vector_store,
        settings=settings,
    )


@router.post(
    "/documents",
    response_model=RagIngestResponse,
    summary="Upload and index a document into the RAG vector database",
    description=(
        "Extracts text from PDF, TXT, MD, CSV, or JSON files, chunks it with LangChain "
        "RecursiveCharacterTextSplitter, embeds with Gemini embeddings, and stores vectors in Qdrant."
    ),
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def upload_rag_document(
    file: UploadFile = File(...),
    auth: AuthContext = Depends(get_auth_context),
    service: RagService = Depends(get_rag_service),
) -> RagIngestResponse:
    raw_bytes = await file.read()
    return await service.ingest_file(
        filename=file.filename or "document.txt",
        content_type=file.content_type or "application/octet-stream",
        raw_bytes=raw_bytes,
        owner_id=auth.user_id,
    )


@router.get(
    "/documents",
    response_model=RagDocumentListResponse,
    summary="List indexed knowledge-base documents owned by the caller",
)
def list_rag_documents(
    auth: AuthContext = Depends(get_auth_context),
    service: RagService = Depends(get_rag_service),
) -> RagDocumentListResponse:
    return service.list_documents(owner_id=auth.user_id)


@router.delete(
    "/documents/{document_id}",
    response_model=RagDeleteResponse,
    summary="Delete an indexed document and its vector embeddings",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def delete_rag_document(
    document_id: str,
    auth: AuthContext = Depends(require_modify_authorization),
    service: RagService = Depends(get_rag_service),
) -> RagDeleteResponse:
    return service.delete_document(owner_id=auth.user_id, document_id=document_id)


@router.post(
    "/query",
    response_model=RagQueryResponse,
    summary="Query indexed documents using LangChain RAG + Qdrant retrieval",
    description="Retrieves top-k relevant chunks scoped to the caller and returns a grounded answer with citations.",
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def query_rag_knowledge_base(
    request: RagQueryRequest,
    auth: AuthContext = Depends(get_auth_context),
    service: RagService = Depends(get_rag_service),
) -> RagQueryResponse:
    return await service.query(request=request, owner_id=auth.user_id)
