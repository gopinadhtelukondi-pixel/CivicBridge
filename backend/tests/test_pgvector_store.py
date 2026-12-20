import unittest
from datetime import date, timedelta
from unittest.mock import patch

from langchain_core.documents import Document as TextDocument
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.knowledge_base import vector_store
from app.models import ChatMessage, Conversation, Department, Document, User
from app.rag.response import format_hybrid_sources


class FakeEmbeddings:
    def embed_documents(self, texts):
        return [self.embed_query(value) for value in texts]

    def embed_query(self, value):
        vector = [0.0] * 384
        vector[0] = 1.0 if "pension" in value.lower() else 0.0
        vector[1] = 1.0 if "health" in value.lower() else 0.0
        return vector


class PgVectorStoreTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        with self.engine.begin() as connection:
            connection.execute(text("""CREATE TABLE document_chunks (
                chunk_id VARCHAR(36) PRIMARY KEY, document_id INTEGER NOT NULL,
                document_version INTEGER NOT NULL, chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL, embedding TEXT NOT NULL, metadata TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(document_id, document_version, chunk_index))"""))
        self.session = sessionmaker(bind=self.engine)()
        self.department = Department(name="Health")
        self.session.add(self.department)
        self.session.flush()
        self.store = vector_store.PgVectorStore(self.engine)
        self.embedding_patch = patch.object(vector_store, "get_embedding_model", return_value=FakeEmbeddings())
        self.embedding_patch.start()
        self.add_document(1, "approved.pdf", department_id=self.department.id)

    def tearDown(self):
        self.embedding_patch.stop()
        self.session.close()
        self.engine.dispose()

    def add_document(self, doc_id, filename, status="approved", processing="processed", version=1,
                     department_id=None, valid_until=None):
        doc = Document(id=doc_id, filename=filename, category="Benefits", file_path="unused",
                       status=status, processing_status=processing, version=version,
                       department_id=department_id, valid_until=valid_until)
        self.session.add(doc)
        self.session.commit()
        return doc

    def chunk(self, text_value, doc_id=1, version=1, page=0):
        return TextDocument(page_content=text_value, metadata={
            "document_id": str(doc_id), "document_version": version, "page": page,
            "file_name": "stale-metadata.pdf", "category": "Benefits",
        })

    def test_insert_and_similarity_retrieval_returns_live_citation_metadata(self):
        chunk = self.chunk("Pension application process")
        self.store.add_documents([chunk], ["chunk-1"])
        results = self.store.similarity_search("pension", document_versions={"1": 1})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].metadata["file_name"], "approved.pdf")
        sources = format_hybrid_sources(results, [])
        self.assertEqual(sources[0]["file_name"], "approved.pdf")

    def test_approval_processing_department_and_validity_filters_are_enforced(self):
        self.add_document(2, "pending.pdf", status="pending", department_id=self.department.id)
        self.add_document(3, "processing.pdf", processing="processing", department_id=self.department.id)
        self.add_document(4, "expired.pdf", department_id=self.department.id, valid_until=date.today() - timedelta(days=1))
        self.add_document(5, "other-department.pdf", department_id=999)
        chunks = [self.chunk("Pension document", doc_id=i) for i in range(1, 6)]
        self.store.add_documents(chunks, [f"chunk-{i}" for i in range(1, 6)])
        versions = {str(i): 1 for i in range(1, 6)}
        results = self.store.similarity_search("pension", document_versions=versions, department_id=self.department.id)
        self.assertEqual([item.metadata["file_name"] for item in results], ["approved.pdf"])

    def test_reprocessing_upserts_existing_chunk_without_duplicates(self):
        chunk = self.chunk("Old text")
        self.store.add_documents([chunk], ["same-id"])
        self.store.add_documents([self.chunk("Updated pension text")], ["same-id"])
        with self.engine.connect() as connection:
            count = connection.execute(text("SELECT count(*) FROM document_chunks")).scalar_one()
            content = connection.execute(text("SELECT content FROM document_chunks WHERE chunk_id='same-id'")).scalar_one()
        self.assertEqual(count, 1)
        self.assertEqual(content, "Updated pension text")

    def test_old_document_version_is_not_retrievable_after_version_replacement(self):
        current = self.session.query(Document).filter(Document.id == 1).one()
        current.version = 2
        self.session.commit()
        self.store.add_documents([self.chunk("Pension v1", version=1), self.chunk("Pension v2", version=2)], ["v1", "v2"])
        results = self.store.similarity_search("pension", document_versions={"1": 2})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].metadata["document_version"], 2)


if __name__ == "__main__":
    unittest.main()
