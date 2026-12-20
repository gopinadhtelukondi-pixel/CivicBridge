"""Business logic for indexing approved documents into pgvector."""
import json
import logging

from sqlalchemy.orm import Session

from app.core.storage import materialize_stored_file
from app.knowledge_base.chunking import split_documents
from app.knowledge_base.text_extractor import extract_text
from app.knowledge_base.vector_store import delete_documents, delete_document_vectors, store_documents
from app.models.document import Document

logger = logging.getLogger(__name__)


def index_approved_document(db: Session, document: Document):
    """Index a document version and keep an older indexed version until success."""
    claimed = db.query(Document).filter(
        Document.id == document.id,
        Document.status == "approved",
        Document.processing_status != "processing"
    ).update({Document.processing_status: "processing"}, synchronize_session=False)
    if claimed != 1:
        db.rollback()
        raise ValueError("This document is already being processed.")

    db.commit()
    db.refresh(document)
    old_vector_ids = json.loads(document.vector_ids or "[]")
    new_version = document.version + (1 if old_vector_ids else 0)

    new_vector_ids = []
    try:
        with materialize_stored_file(document.file_path) as source_path:
            pages = extract_text(source_path)
        if not pages:
            raise ValueError("No readable text was found in this document.")

        for page in pages:
            page.metadata.update({
                "document_id": str(document.id),
                "document_version": new_version,
                "file_name": document.filename,
                "title": document.title or document.filename,
                "category": document.category,
                "department_id": document.department_id,
                "valid_from": document.valid_from.isoformat() if document.valid_from else None,
                "valid_until": document.valid_until.isoformat() if document.valid_until else None,
                "approval_status": "approved",
                "processing_status": "processed"
            })

        chunks = split_documents(pages)
        if not chunks:
            raise ValueError("Document text could not be divided into searchable sections.")

        new_vector_ids = store_documents(chunks)
        if not new_vector_ids:
            raise ValueError("No document sections were indexed.")

        document.version = new_version
        document.vector_ids = json.dumps(new_vector_ids)
        document.processing_status = "processed"
        document.rejection_reason = None
        db.commit()

        # The database now points to the new version, so old vectors are no
        # longer eligible for retrieval even if this cleanup needs a retry.
        if old_vector_ids:
            try:
                delete_documents(old_vector_ids)
            except Exception:
                logger.exception("Old vectors remain after reprocessing document %s", document.id)

        return len(new_vector_ids)
    except Exception:
        db.rollback()
        if new_vector_ids:
            try:
                delete_documents(new_vector_ids)
            except Exception:
                logger.exception("Unable to clean up failed vectors for document %s", document.id)
                try:
                    delete_document_vectors(document.id, version=new_version)
                except Exception:
                    logger.exception("Unable to clean partial vectors for document %s", document.id)
        else:
            try:
                delete_document_vectors(document.id, version=new_version)
            except Exception:
                logger.exception("Unable to clean partial vectors for document %s", document.id)
        document.processing_status = "failed"
        db.commit()
        logger.exception("Document processing failed for document %s", document.id)
        raise
