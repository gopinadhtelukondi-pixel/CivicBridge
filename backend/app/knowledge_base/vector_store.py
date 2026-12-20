'''
- PostgreSQL stores application records.
- Qdrant stores searchable document vectors.
- LangChain connects the embedding model and vector database.
- FastAPI handles requests and application logic.


Qdrant is a Vector Database. 
In CivicBridge, we use it to store document embeddings so that we can retrieve relevant information when a citizen asks a question.

For example:
1. We upload a government PDF.
2. LangChain extracts its text.
3. The text is divided into smaller chunks.
4. The embedding model converts each chunk into a numerical vector.
5. Qdrant stores those vectors along with their text and metadata.
6. When a citizen asks a question, Qdrant helps find relevant chunks.


2. Why do we need Docker?
Think of Qdrant as software that needs to run somewhere.
We could install and configure Qdrant directly on Windows, but that can involve environment and dependency-management issues.
Docker makes this easier.
Docker runs Qdrant inside an isolated environment called a container.

Think of it this way:
- Docker = A platform that runs containers.
- Container = An isolated environment where an application runs.
- Qdrant = The application running inside that container.

'''



import os
import logging
import uuid

from functools import lru_cache
from dotenv import load_dotenv

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, FilterSelector, MatchValue, VectorParams

from langchain_qdrant import QdrantVectorStore

from app.knowledge_base.embeddings import get_embedding_model


load_dotenv()

logger = logging.getLogger(__name__)


# Qdrant configuration
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY") or None

COLLECTION_NAME = os.getenv(
    "QDRANT_COLLECTION",
    "civicbridge_knowledge"
)


@lru_cache(maxsize=1)
def get_vector_store():

    try:
        if not QDRANT_URL:
            raise ValueError("QDRANT_URL is not configured")

        # Connect to Qdrant
        client = QdrantClient(
            url=QDRANT_URL,
            api_key=QDRANT_API_KEY,
            timeout=30
        )

        # Initialize embedding model
        embedding_model = get_embedding_model()

        # Determine embedding dimensions
        sample_vector = embedding_model.embed_query(
            "CivicBridge knowledge base"
        )

        vector_size = len(sample_vector)

        # Create collection if it does not exist
        if not client.collection_exists(COLLECTION_NAME):

            client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=Distance.COSINE
                )
            )

            logger.info(
                "Created Qdrant collection: %s",
                COLLECTION_NAME
            )

        # Connect LangChain with Qdrant
        vector_store = QdrantVectorStore(
            client=client,
            collection_name=COLLECTION_NAME,
            embedding=embedding_model
        )

        logger.info("Connected to Qdrant successfully")

        return vector_store

    except Exception:
        logger.exception("Qdrant initialization failed")
        raise


def store_documents(chunks):

    if not chunks:
        logger.warning("No document chunks to store")
        return []

    try:
        vector_store = get_vector_store()

        chunk_ids = []

        for index, chunk in enumerate(chunks):

            # Generate deterministic identity
            identity = (
                f"{chunk.metadata.get('document_id', '')}:"
                f"{chunk.metadata.get('document_version', '')}:"
                f"{chunk.metadata.get('page', '')}:"
                f"{index}:"
                f"{chunk.page_content}"
            )

            # Generate a valid deterministic UUID
            chunk_id = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    identity
                )
            )

            chunk_ids.append(chunk_id)

        # Store documents and embeddings
        vector_store.add_documents(
            documents=chunks,
            ids=chunk_ids
        )

        logger.info(
            "Successfully stored %d chunks",
            len(chunks)
        )

        return chunk_ids

    except Exception:
        logger.exception("Failed to store documents in Qdrant")
        raise


def delete_documents(chunk_ids):

    if not chunk_ids:
        logger.warning("No chunk IDs provided for deletion")
        return

    try:
        vector_store = get_vector_store()

        vector_store.delete(ids=chunk_ids)

        logger.info(
            "Successfully deleted %d chunks",
            len(chunk_ids)
        )

    except Exception:
        logger.exception("Failed to delete Qdrant documents")
        raise


def delete_document_vectors(document_id, version=None):
    """Delete indexed chunks for a document or one specific version."""
    try:
        vector_store = get_vector_store()
        conditions = [
            FieldCondition(
                key="metadata.document_id",
                match=MatchValue(value=str(document_id))
            )
        ]
        if version is not None:
            conditions.append(
                FieldCondition(
                    key="metadata.document_version",
                    match=MatchValue(value=version)
                )
            )
        vector_store.client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=FilterSelector(filter=Filter(must=conditions))
        )
    except Exception:
        logger.exception("Failed to delete vectors for document %s", document_id)
        raise
