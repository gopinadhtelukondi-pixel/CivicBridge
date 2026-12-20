"""Access-controlled semantic search over the CivicBridge pgvector store."""
import logging

from app.knowledge_base.vector_store import get_retriever

logger = logging.getLogger(__name__)


def retrieve_documents(question, k=5, category=None, document_versions=None, department_id=None):
    if not question or not question.strip():
        raise ValueError("Question cannot be empty")
    try:
        retriever = get_retriever(
            k=k,
            category=category,
            document_versions=document_versions,
            department_id=department_id,
        )
        if retriever is None:
            return []
        documents = retriever.invoke(question)
        logger.info("Retrieved %d document chunks from pgvector", len(documents))
        return documents
    except Exception:
        logger.exception("Document retrieval from pgvector failed")
        raise
