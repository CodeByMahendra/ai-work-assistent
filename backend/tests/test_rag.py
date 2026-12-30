from __future__ import annotations

import io
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient
from langchain_core.documents import Document
from pypdf import PdfWriter
from sqlalchemy.orm import Session

from app.api.routes.rag import get_rag_service
from app.config import Settings, get_settings
from app.core.llm_client import get_llm_client
from app.db.session import get_db
from app.main import create_app
from app.modules.rag.service import RagService
from app.modules.rag.vector_store import QdrantVectorStore


class FakeEmbeddings:
    """Deterministic lightweight embeddings for isolated RAG tests."""

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    async def aembed_query(self, text: str) -> list[float]:
        return self._embed(text)

    @staticmethod
    def _embed(text: str) -> list[float]:
        lower = text.lower()
        return [
            1.0 if "leave" in lower or "policy" in lower else 0.1,
            1.0 if "python" in lower or "fastapi" in lower else 0.1,
            1.0 if "budget" in lower or "q4" in lower else 0.1,
            0.5,
        ]


from langchain_core.runnables import RunnableLambda


def make_fake_chat_model() -> RunnableLambda:
    """Deterministic LangChain Runnable returning a grounded answer."""
    return RunnableLambda(
        lambda _x: "According to [policy.txt], employees receive 20 paid leave days per year."
    )


def _make_memory_qdrant(settings: Settings) -> QdrantVectorStore:
    from qdrant_client import QdrantClient

    store = QdrantVectorStore(settings)
    store._client = QdrantClient(location=":memory:")
    store._mode = "qdrant_local"
    return store


def test_rag_ingest_list_query_and_delete_with_owner_isolation(
    test_settings: Settings,
    mock_llm_client: MagicMock,
    db_session: Session,
) -> None:
    rag_settings = test_settings.model_copy(
        update={
            "qdrant_collection_name": "test_rag_docs",
            "gemini_embedding_model": "gemini-embedding-001",
            "rag_chunk_size": 300,
            "rag_chunk_overlap": 50,
            "rag_top_k_default": 3,
        }
    )
    vector_store = _make_memory_qdrant(rag_settings)
    rag_service = RagService(
        db=db_session,
        vector_store=vector_store,
        settings=rag_settings,
        embeddings=FakeEmbeddings(),
        chat_llm=make_fake_chat_model(),
    )

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: rag_settings
    app.dependency_overrides[get_llm_client] = lambda: mock_llm_client
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_rag_service] = lambda: rag_service

    with TestClient(app) as client:
        # 1. Upload TXT document as alice
        upload_resp = client.post(
            "/api/v1/rag/documents",
            headers={"X-User-ID": "alice"},
            files={
                "file": (
                    "policy.txt",
                    b"Company leave policy: all full-time employees receive 20 paid leave days annually.",
                    "text/plain",
                )
            },
        )
        assert upload_resp.status_code == 200
        doc_data = upload_resp.json()["document"]
        doc_id = doc_data["id"]
        assert doc_data["filename"] == "policy.txt"
        assert doc_data["chunk_count"] >= 1
        assert upload_resp.json()["vector_store_mode"] == "qdrant_local"

        # 2. Alice lists her document; Bob sees zero documents
        assert client.get("/api/v1/rag/documents", headers={"X-User-ID": "alice"}).json()["count"] == 1
        assert client.get("/api/v1/rag/documents", headers={"X-User-ID": "bob"}).json()["count"] == 0

        # 3. Alice queries her knowledge base -> gets grounded answer + citation
        q_resp = client.post(
            "/api/v1/rag/query",
            headers={"X-User-ID": "alice"},
            json={"question": "How many leave days does the policy allow?"},
        )
        assert q_resp.status_code == 200, q_resp.text
        q_body = q_resp.json()
        assert q_body["success"] is True
        assert "20 paid leave days" in q_body["answer"]
        assert q_body["retrieved_chunks"] >= 1
        assert q_body["sources"][0]["filename"] == "policy.txt"
        assert q_body["sources"][0]["document_id"] == doc_id

        # 4. Bob gets zero matching chunks because retrieval is owner-scoped
        bob_q = client.post(
            "/api/v1/rag/query",
            headers={"X-User-ID": "bob"},
            json={"question": "How many leave days does the policy allow?"},
        )
        assert bob_q.status_code == 200
        assert bob_q.json()["retrieved_chunks"] == 0

        # 5. Bob cannot delete Alice's document (403)
        forbid = client.delete(
            f"/api/v1/rag/documents/{doc_id}",
            headers={"X-User-ID": "bob"},
        )
        assert forbid.status_code == 403

        # 6. Alice deletes her document and its vectors
        del_resp = client.delete(
            f"/api/v1/rag/documents/{doc_id}",
            headers={"X-User-ID": "alice"},
        )
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted_document_id"] == doc_id
        assert client.get("/api/v1/rag/documents", headers={"X-User-ID": "alice"}).json()["count"] == 0

        # Query after delete returns zero chunks
        after_q = client.post(
            "/api/v1/rag/query",
            headers={"X-User-ID": "alice"},
            json={"question": "How many leave days?"},
        )
        assert after_q.json()["retrieved_chunks"] == 0

    vector_store.close()


def test_rag_rejects_unsupported_file_type_and_empty_file(
    test_settings: Settings,
    mock_llm_client: MagicMock,
    db_session: Session,
) -> None:
    vector_store = _make_memory_qdrant(test_settings)
    rag_service = RagService(
        db=db_session,
        vector_store=vector_store,
        settings=test_settings,
        embeddings=FakeEmbeddings(),
        chat_llm=make_fake_chat_model(),
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_llm_client] = lambda: mock_llm_client
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_rag_service] = lambda: rag_service

    with TestClient(app) as client:
        bad_ext = client.post(
            "/api/v1/rag/documents",
            files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
        )
        assert bad_ext.status_code == 422

        empty = client.post(
            "/api/v1/rag/documents",
            files={"file": ("empty.txt", b"", "text/plain")},
        )
        assert empty.status_code == 422

    vector_store.close()


def test_rag_handles_invalid_pdf_gracefully(
    test_settings: Settings,
    mock_llm_client: MagicMock,
    db_session: Session,
) -> None:
    vector_store = _make_memory_qdrant(test_settings)
    rag_service = RagService(
        db=db_session,
        vector_store=vector_store,
        settings=test_settings,
        embeddings=FakeEmbeddings(),
        chat_llm=make_fake_chat_model(),
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_llm_client] = lambda: mock_llm_client
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_rag_service] = lambda: rag_service

    with TestClient(app) as client:
        bad_pdf = client.post(
            "/api/v1/rag/documents",
            files={"file": ("broken.pdf", b"not a real pdf", "application/pdf")},
        )
        assert bad_pdf.status_code == 422

    vector_store.close()
