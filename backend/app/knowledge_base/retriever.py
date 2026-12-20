
import logging
import os

from qdrant_client.models import (
    Filter,
    FieldCondition,
    MatchValue
)

from app.knowledge_base.vector_store import get_vector_store


logger = logging.getLogger(__name__)


def get_retriever(
    k=5,
    category=None,
    document_versions=None,
    department_id=None
):
    """
    Create a Qdrant retriever.

    Args:
        k: Number of relevant chunks to retrieve.
        category: Optional document category filter.

    Returns:
        LangChain retriever.
    """

    try:
        if k < 1:
            raise ValueError("k must be at least 1")

        if not document_versions:
            return None

        vector_store = get_vector_store()

        search_kwargs = {"k": k}

        # Retrieval is restricted to approved content even if other vectors
        # happen to be present in the collection.
        filter_conditions = [
            FieldCondition(
                key="metadata.approval_status",
                match=MatchValue(value="approved")
            ),
            FieldCondition(
                key="metadata.processing_status",
                match=MatchValue(value="processed")
            )
        ]

        # Apply category filter when provided
        if category:
            filter_conditions.append(
                FieldCondition(
                    key="metadata.category",
                    match=MatchValue(value=category)
                )
            )

        if department_id is not None:
            filter_conditions.append(
                FieldCondition(
                    key="metadata.department_id",
                    match=MatchValue(value=department_id)
                )
            )

        active_document_versions = [
            Filter(must=[
                FieldCondition(
                    key="metadata.document_id",
                    match=MatchValue(value=document_id)
                ),
                FieldCondition(
                    key="metadata.document_version",
                    match=MatchValue(value=version)
                )
            ])
            for document_id, version in document_versions.items()
        ]

        search_kwargs["filter"] = Filter(
            must=filter_conditions,
            should=active_document_versions
        )

        # Similarity score filtering prevents an unrelated nearest-neighbour
        # from being presented as civic evidence and enables external fallback.
        threshold = float(os.getenv("RAG_RELEVANCE_THRESHOLD", "0.25"))
        if not 0 <= threshold <= 1:
            raise ValueError("RAG_RELEVANCE_THRESHOLD must be between 0 and 1")
        search_kwargs["score_threshold"] = threshold
        retriever = vector_store.as_retriever(
            search_type="similarity_score_threshold",
            search_kwargs=search_kwargs
        )
        logger.info(
            "Qdrant retriever initialized successfully"
        )
        return retriever

    except Exception:
        logger.exception(
            "Failed to initialize Qdrant retriever"
        )
        raise


def retrieve_documents(
    question,
    k=5,
    category=None,
    document_versions=None,
    department_id=None
):
    """
    Retrieve relevant document chunks for a question.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    try:
        retriever = get_retriever(
            k=k,
            category=category,
            document_versions=document_versions,
            department_id=department_id
        )

        if retriever is None:
            return []

        documents = retriever.invoke(question)

        logger.info(
            "Retrieved %d document chunks",
            len(documents)
        )

        return documents

    except Exception:
        logger.exception(
            "Document retrieval failed"
        )
        raise
