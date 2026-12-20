"""Persist and retrieve CivicBridge document chunks with PostgreSQL pgvector.

SQLite remains supported for local development and tests. Production vector
search uses PostgreSQL's cosine-distance operator and the vector index created
by migration 0005.
"""
import json
import logging
import math
import os
import uuid
from functools import lru_cache

from langchain_core.documents import Document
from sqlalchemy import bindparam, text

from app.database import DATABASE_URL, engine
from app.knowledge_base.embeddings import get_embedding_model

logger = logging.getLogger(__name__)
VECTOR_SIZE = 384


def _is_sqlite():
    return engine.dialect.name == "sqlite"


@lru_cache(maxsize=1)
def get_vector_store():
    """Return this module as the vector-store facade after validating config."""
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is not configured")
    if not _is_sqlite() and engine.dialect.name != "postgresql":
        raise ValueError("pgvector requires PostgreSQL (SQLite is supported for local use)")
    return PgVectorStore()


class PgVectorStore:
    def __init__(self, database_engine=None):
        self.engine = database_engine or engine
        self.is_sqlite = self.engine.dialect.name == "sqlite"

    def add_documents(self, documents, ids):
        if len(documents) != len(ids):
            raise ValueError("Each document must have exactly one chunk ID")
        if not documents:
            return
        vectors = get_embedding_model().embed_documents([doc.page_content for doc in documents])
        if len(vectors) != len(documents):
            raise ValueError("Embedding model returned an unexpected number of vectors")

        if self.is_sqlite:
            statement = text("""INSERT INTO document_chunks
                (chunk_id, document_id, document_version, chunk_index, content, embedding, metadata)
                VALUES (:chunk_id, :document_id, :document_version, :chunk_index, :content, :embedding, :metadata)
                ON CONFLICT(chunk_id) DO UPDATE SET document_id=excluded.document_id,
                document_version=excluded.document_version, chunk_index=excluded.chunk_index,
                content=excluded.content, embedding=excluded.embedding, metadata=excluded.metadata""")
        else:
            statement = text("""INSERT INTO document_chunks
                (chunk_id, document_id, document_version, chunk_index, content, embedding, metadata)
                VALUES (:chunk_id, :document_id, :document_version, :chunk_index, :content,
                        CAST(:embedding AS extensions.vector), CAST(:metadata AS jsonb))
                ON CONFLICT(chunk_id) DO UPDATE SET document_id=EXCLUDED.document_id,
                document_version=EXCLUDED.document_version, chunk_index=EXCLUDED.chunk_index,
                content=EXCLUDED.content, embedding=EXCLUDED.embedding, metadata=EXCLUDED.metadata""")

        rows = []
        for index, (document, chunk_id, vector) in enumerate(zip(documents, ids, vectors)):
            if len(vector) != VECTOR_SIZE:
                raise ValueError(f"Expected {VECTOR_SIZE}-dimensional embeddings")
            metadata = dict(document.metadata)
            rows.append({
                "chunk_id": chunk_id,
                "document_id": int(metadata["document_id"]),
                "document_version": int(metadata["document_version"]),
                "chunk_index": index,
                "content": document.page_content,
                "embedding": json.dumps([float(value) for value in vector]),
                "metadata": json.dumps(metadata, ensure_ascii=False),
            })
        with self.engine.begin() as connection:
            connection.execute(statement, rows)

    def delete(self, ids):
        if not ids:
            return
        with self.engine.begin() as connection:
            connection.execute(text("DELETE FROM document_chunks WHERE chunk_id IN :ids").bindparams(
                bindparam("ids", expanding=True)), {"ids": list(ids)})

    def delete_document(self, document_id, version=None):
        query = "DELETE FROM document_chunks WHERE document_id = :document_id"
        params = {"document_id": int(document_id)}
        if version is not None:
            query += " AND document_version = :version"
            params["version"] = int(version)
        with self.engine.begin() as connection:
            connection.execute(text(query), params)

    def similarity_search(self, query, k=5, category=None, document_versions=None,
                          department_id=None, score_threshold=0.25):
        if not document_versions:
            return []
        vector = get_embedding_model().embed_query(query)
        if len(vector) != VECTOR_SIZE:
            raise ValueError(f"Expected {VECTOR_SIZE}-dimensional query embedding")
        params = {"limit": int(k)}
        filters = [
            "d.status = 'approved'", "d.processing_status = 'processed'",
            "d.version = c.document_version",
            "(d.valid_from IS NULL OR d.valid_from <= CURRENT_DATE)",
            "(d.valid_until IS NULL OR d.valid_until >= CURRENT_DATE)",
        ]
        if category:
            filters.append("d.category = :category")
            params["category"] = category
        if department_id is not None:
            filters.append("d.department_id = :department_id")
            params["department_id"] = int(department_id)

        if self.is_sqlite:
            version_cases = []
            for index, (doc_id, version) in enumerate(document_versions.items()):
                params[f"doc_id_{index}"] = int(doc_id)
                params[f"version_{index}"] = int(version)
                version_cases.append(f"(c.document_id = :doc_id_{index} AND c.document_version = :version_{index})")
            query_text = """SELECT c.content, c.embedding, c.metadata, d.filename, d.title, d.category,
                d.department_id, d.version, d.status, d.processing_status
                FROM document_chunks c JOIN documents d ON d.id=c.document_id
                WHERE (""" + " OR ".join(version_cases) + ") AND " + " AND ".join(filters)
            statement = text(query_text)
            with self.engine.connect() as connection:
                rows = connection.execute(statement, params).mappings().all()
            results = []
            norm_query = math.sqrt(sum(float(v) ** 2 for v in vector)) or 1.0
            for row in rows:
                stored = json.loads(row["embedding"])
                norm_stored = math.sqrt(sum(float(v) ** 2 for v in stored)) or 1.0
                cosine = sum(float(a) * float(b) for a, b in zip(vector, stored)) / (norm_query * norm_stored)
                score = cosine
                if score >= score_threshold:
                    results.append((score, row))
            results.sort(key=lambda item: item[0], reverse=True)
            results = results[:k]
        else:
            version_cases = []
            for index, (doc_id, version) in enumerate(document_versions.items()):
                params[f"doc_id_{index}"] = int(doc_id)
                params[f"version_{index}"] = int(version)
                version_cases.append(f"(c.document_id = :doc_id_{index} AND c.document_version = :version_{index})")
            if not version_cases:
                return []
            statement = text("""SELECT c.content, c.metadata, d.filename, d.title, d.category,
                d.department_id, d.version, d.status, d.processing_status,
                1 - (c.embedding <=> CAST(:query_vector AS extensions.vector)) AS score
                FROM document_chunks c JOIN documents d ON d.id=c.document_id
                WHERE (""" + " OR ".join(version_cases) + ") AND " + " AND ".join(filters) +
                " ORDER BY c.embedding <=> CAST(:query_vector AS extensions.vector) LIMIT :limit")
            params["query_vector"] = json.dumps([float(value) for value in vector])
            with self.engine.connect() as connection:
                rows = connection.execute(statement, params).mappings().all()
            results = [(float(row["score"]), row) for row in rows if float(row["score"]) >= score_threshold]

        documents = []
        for score, row in results:
            metadata = json.loads(row["metadata"]) if isinstance(row["metadata"], str) else dict(row["metadata"])
            metadata.update({
                "file_name": row["filename"], "title": row["title"] or row["filename"],
                "category": row["category"], "department_id": row["department_id"],
                "document_version": row["version"], "approval_status": row["status"],
                "processing_status": row["processing_status"], "score": score,
            })
            documents.append(Document(page_content=row["content"], metadata=metadata))
        return documents


class _Retriever:
    def __init__(self, vector_store, k, category, document_versions, department_id, threshold):
        self.vector_store = vector_store
        self.options = (k, category, document_versions, department_id, threshold)

    def invoke(self, query):
        k, category, versions, department_id, threshold = self.options
        return self.vector_store.similarity_search(query, k, category, versions, department_id, threshold)


def store_documents(chunks):
    if not chunks:
        logger.warning("No document chunks to store")
        return []
    ids = []
    for index, chunk in enumerate(chunks):
        identity = (f"{chunk.metadata.get('document_id', '')}:{chunk.metadata.get('document_version', '')}:"
                    f"{chunk.metadata.get('page', '')}:{index}:{chunk.page_content}")
        ids.append(str(uuid.uuid5(uuid.NAMESPACE_URL, identity)))
    get_vector_store().add_documents(chunks, ids)
    logger.info("Stored %d chunks in pgvector", len(ids))
    return ids


def delete_documents(chunk_ids):
    if chunk_ids:
        get_vector_store().delete(chunk_ids)


def delete_document_vectors(document_id, version=None):
    get_vector_store().delete_document(document_id, version)


def get_retriever(k=5, category=None, document_versions=None, department_id=None):
    if k < 1:
        raise ValueError("k must be at least 1")
    threshold = float(os.getenv("RAG_RELEVANCE_THRESHOLD", "0.25"))
    if not 0 <= threshold <= 1:
        raise ValueError("RAG_RELEVANCE_THRESHOLD must be between 0 and 1")
    if not document_versions:
        return None
    return _Retriever(get_vector_store(), k, category, document_versions, department_id, threshold)
