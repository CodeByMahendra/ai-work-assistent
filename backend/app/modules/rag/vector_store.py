from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.config import BACKEND_DIR, Settings, get_settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Single vector search result with similarity score and source metadata."""

    document: Document
    score: float


class QdrantVectorStore:
    """Reusable Qdrant wrapper supporting local persistent disk storage or Qdrant Cloud."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._collection_name = settings.qdrant_collection_name
        self._client: QdrantClient | None = None
        self._lock = threading.Lock()
        self._mode = "qdrant_cloud" if (settings.qdrant_url and settings.qdrant_url.strip()) else "qdrant_local"

    @property
    def mode(self) -> str:
        return self._mode

    def _get_client(self) -> QdrantClient:
        if self._client is not None:
            return self._client

        with self._lock:
            if self._client is None:
                if self._mode == "qdrant_cloud":
                    api_key = self._settings.qdrant_api_key.get_secret_value().strip() or None
                    self._client = QdrantClient(
                        url=self._settings.qdrant_url.strip(),
                        api_key=api_key,
                        timeout=30,
                    )
                    logger.info(
                        "Initialized Qdrant Cloud client (collection=%s)",
                        self._collection_name,
                    )
                else:
                    raw_path = Path(self._settings.qdrant_path)
                    resolved_path = raw_path if raw_path.is_absolute() else (BACKEND_DIR / raw_path)
                    resolved_path.mkdir(parents=True, exist_ok=True)
                    self._client = QdrantClient(path=str(resolved_path))
                    logger.info(
                        "Initialized local persistent Qdrant vector DB (path=%s, collection=%s)",
                        resolved_path,
                        self._collection_name,
                    )
        return self._client

    def close(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.close()
                except Exception as exc:  # pragma: no cover - defensive cleanup
                    logger.warning("Error closing Qdrant client: %s", type(exc).__name__)
                self._client = None

    def _ensure_collection(self, vector_size: int) -> None:
        client = self._get_client()
        if client.collection_exists(self._collection_name):
            return
        client.create_collection(
            collection_name=self._collection_name,
            vectors_config=qmodels.VectorParams(
                size=vector_size,
                distance=qmodels.Distance.COSINE,
            ),
        )
        logger.info(
            "Created Qdrant collection '%s' (vector_size=%d, distance=COSINE)",
            self._collection_name,
            vector_size,
        )

    def upsert_documents(
        self,
        *,
        documents: list[Document],
        embeddings: list[list[float]],
        owner_id: str,
        document_id: str,
    ) -> int:
        if not documents or not embeddings:
            return 0
        if len(documents) != len(embeddings):
            raise ValueError("Number of documents and embeddings must match.")

        vector_size = len(embeddings[0])
        self._ensure_collection(vector_size)
        client = self._get_client()

        points: list[qmodels.PointStruct] = []
        for idx, (doc, vector) in enumerate(zip(documents, embeddings)):
            payload: dict[str, Any] = {
                "text": doc.page_content,
                "owner_id": owner_id,
                "document_id": document_id,
                "filename": doc.metadata.get("filename", "document"),
                "chunk_index": int(doc.metadata.get("chunk_index", idx)),
                "page": doc.metadata.get("page"),
            }
            points.append(
                qmodels.PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload=payload,
                )
            )

        client.upsert(collection_name=self._collection_name, points=points, wait=True)
        return len(points)

    def similarity_search(
        self,
        *,
        query_embedding: list[float],
        owner_id: str,
        top_k: int = 4,
        document_ids: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        client = self._get_client()
        if not client.collection_exists(self._collection_name):
            return []

        must_conditions: list[qmodels.Condition] = [
            qmodels.FieldCondition(
                key="owner_id",
                match=qmodels.MatchValue(value=owner_id),
            )
        ]
        if document_ids:
            must_conditions.append(
                qmodels.FieldCondition(
                    key="document_id",
                    match=qmodels.MatchAny(any=document_ids),
                )
            )

        search_filter = qmodels.Filter(must=must_conditions)

        # qdrant-client >= 1.10 provides query_points(); handle gracefully.
        response = client.query_points(
            collection_name=self._collection_name,
            query=query_embedding,
            query_filter=search_filter,
            limit=top_k,
            with_payload=True,
        )
        points = getattr(response, "points", []) or []

        results: list[RetrievedChunk] = []
        for point in points:
            payload = point.payload or {}
            text = str(payload.get("text", "")).strip()
            if not text:
                continue
            doc = Document(
                page_content=text,
                metadata={
                    "document_id": payload.get("document_id", ""),
                    "filename": payload.get("filename", "document"),
                    "chunk_index": payload.get("chunk_index", 0),
                    "page": payload.get("page"),
                    "owner_id": payload.get("owner_id", owner_id),
                },
            )
            results.append(RetrievedChunk(document=doc, score=round(float(point.score or 0.0), 4)))
        return results

    def delete_document_vectors(self, *, owner_id: str, document_id: str) -> None:
        client = self._get_client()
        if not client.collection_exists(self._collection_name):
            return

        delete_filter = qmodels.Filter(
            must=[
                qmodels.FieldCondition(
                    key="owner_id",
                    match=qmodels.MatchValue(value=owner_id),
                ),
                qmodels.FieldCondition(
                    key="document_id",
                    match=qmodels.MatchValue(value=document_id),
                ),
            ]
        )
        client.delete(
            collection_name=self._collection_name,
            points_selector=qmodels.FilterSelector(filter=delete_filter),
            wait=True,
        )


_vector_store_instance: QdrantVectorStore | None = None


def get_vector_store(settings: Settings | None = None) -> QdrantVectorStore:
    """Return the shared QdrantVectorStore singleton."""
    global _vector_store_instance
    if _vector_store_instance is None:
        _vector_store_instance = QdrantVectorStore(settings or get_settings())
    return _vector_store_instance


def close_vector_store() -> None:
    """Close and reset the shared QdrantVectorStore singleton."""
    global _vector_store_instance
    if _vector_store_instance is not None:
        _vector_store_instance.close()
        _vector_store_instance = None
