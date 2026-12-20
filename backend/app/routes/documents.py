"""Admin document intake, approval and processing routes."""
import json
import logging
import os
import tempfile
import zipfile
from datetime import date
from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.storage import (
    StoredObjectNotFound,
    StorageError,
    delete_stored_file,
    download_stored_file,
    restore_stored_file,
    store_document_file,
)
from app.database import get_db
from app.knowledge_base.vector_store import delete_document_vectors
from app.models.department import Department
from app.models.document import Document
from app.models.user import User
from app.schemas.admin import DocumentRejection
from app.services.document_service import index_approved_document

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin/documents", tags=["Admin Documents"])

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20")) * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv"}
ALLOWED_CATEGORIES = {"Government Services", "Legal Assistance", "Police Assistance", "Healthcare"}
EXPECTED_MIME = {
    ".pdf": {"application/pdf"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    ".txt": {"text/plain"},
    ".csv": {"text/csv", "application/csv", "application/vnd.ms-excel", "text/plain"}
}


def _restore_document_after_delete_failure(db, document, content, had_vectors):
    try:
        if content is not None:
            restore_stored_file(document.file_path, content)
        if had_vectors:
            db.refresh(document)
            index_approved_document(db, document)
    except Exception:
        logger.exception("Could not fully restore document %s after delete failure", document.id)


def _clean_filename(filename: str) -> str:
    return filename.replace("\\", "/").split("/")[-1].strip()


def _validate_content(content: bytes, extension: str, content_type: str | None):
    mime_type = (content_type or "").split(";")[0].strip().lower()
    if mime_type and mime_type != "application/octet-stream" and mime_type not in EXPECTED_MIME[extension]:
        raise HTTPException(status_code=400, detail="The file content type does not match its extension.")

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.")
    elif extension == ".docx":
        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                infos = archive.infolist()
                if len(infos) > 1000 or sum(item.file_size for item in infos) > 100 * 1024 * 1024:
                    raise HTTPException(status_code=413, detail="The Word document expands beyond the allowed size.")
                if "word/document.xml" not in archive.namelist() or archive.testzip():
                    raise HTTPException(status_code=400, detail="The uploaded Word document is invalid.")
        except (zipfile.BadZipFile, OSError):
            raise HTTPException(status_code=400, detail="The uploaded Word document is invalid.")
    else:
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="Text and CSV files must use UTF-8 encoding.")


def _document_payload(document: Document):
    return {
        "id": document.id,
        "filename": document.filename,
        "title": document.title or document.filename,
        "description": document.description,
        "category": document.category,
        "department_id": document.department_id,
        "department_name": document.department.name if document.department else None,
        "uploaded_by": document.uploaded_by,
        "uploaded_by_name": document.uploader.full_name if document.uploader else None,
        "uploaded_at": document.uploaded_at,
        "status": document.status,
        "processing_status": document.processing_status,
        "rejection_reason": document.rejection_reason,
        "version": document.version,
        "valid_from": document.valid_from,
        "valid_until": document.valid_until
    }


def _validate_readable_file(path: Path, extension: str):
    if extension == ".pdf":
        from pypdf import PdfReader
        if not PdfReader(str(path)).pages:
            raise ValueError("The PDF contains no pages.")
        return
    if extension == ".docx":
        from app.knowledge_base.text_extractor import extract_text
        if not extract_text(path):
            raise ValueError("The Word document contains no readable text.")
        return
    from app.knowledge_base.text_extractor import extract_text
    if not extract_text(path):
        raise ValueError("No readable text was found.")


@router.get("")
def list_documents(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    documents = db.query(Document).order_by(Document.uploaded_at.desc(), Document.id.desc()).all()
    return [_document_payload(document) for document in documents]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    category: str = Form(...),
    file: UploadFile = File(...),
    title: str | None = Form(default=None, max_length=255),
    description: str | None = Form(default=None, max_length=2000),
    department_id: int | None = Form(default=None),
    valid_from: date | None = Form(default=None),
    valid_until: date | None = Form(default=None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    original_name = _clean_filename(file.filename or "")
    extension = Path(original_name).suffix.lower()
    if not original_name or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Upload a PDF, DOCX, TXT, or CSV document.")
    if category not in ALLOWED_CATEGORIES:
        raise HTTPException(status_code=400, detail="Choose a valid document category.")
    if valid_from and valid_until and valid_from > valid_until:
        raise HTTPException(status_code=400, detail="Validity start date must not be after end date.")
    if department_id is not None and not db.query(Department.id).filter(Department.id == department_id).first():
        raise HTTPException(status_code=404, detail="Department not found.")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"File size must not exceed {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    _validate_content(content, extension, file.content_type)

    document = Document(
        filename=original_name,
        title=(title or "").strip() or original_name,
        description=(description or "").strip() or None,
        category=category,
        department_id=department_id,
        uploaded_by=admin.id,
        file_path="pending",
        status="pending",
        processing_status="pending",
        valid_from=valid_from,
        valid_until=valid_until
    )
    stored_path = None
    try:
        with tempfile.TemporaryDirectory(prefix="civicbridge-upload-") as temp_dir:
            validation_path = Path(temp_dir) / f"upload{extension}"
            validation_path.write_bytes(content)
            _validate_readable_file(validation_path, extension)

        db.add(document)
        db.flush()
        stored_path = store_document_file(
            document.id,
            document.version,
            original_name,
            content,
            file.content_type,
        )
        document.file_path = stored_path
        db.commit()
        db.refresh(document)
        logger.info("Admin %s uploaded document %s for review", admin.id, document.id)
        return _document_payload(document)
    except HTTPException:
        db.rollback()
        if stored_path:
            try:
                delete_stored_file(stored_path)
            except Exception:
                logger.warning("Could not clean up an upload after database rollback", exc_info=True)
        raise
    except StorageError as exc:
        db.rollback()
        if stored_path:
            try:
                delete_stored_file(stored_path)
            except Exception:
                logger.warning("Could not clean up an upload after storage failure", exc_info=True)
        logger.warning("Document upload could not be stored: %s", str(exc))
        raise HTTPException(status_code=503, detail="Document storage is unavailable. Please try again.")
    except Exception:
        db.rollback()
        if stored_path:
            try:
                delete_stored_file(stored_path)
            except Exception:
                logger.warning("Could not clean up an upload after database failure", exc_info=True)
        logger.exception("Document upload could not be saved")
        raise HTTPException(status_code=400, detail="The document is invalid, unreadable, or could not be saved.")


@router.post("/{document_id}/approve")
def approve_document(
    document_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    if document.status != "pending":
        raise HTTPException(status_code=409, detail="Only pending documents can be approved.")
    document.status = "approved"
    db.commit()
    try:
        index_approved_document(db, document)
    except Exception:
        raise HTTPException(status_code=422, detail="The document was approved, but indexing failed. It is not available for answers yet.")
    return _document_payload(document)


@router.post("/{document_id}/reject")
def reject_document(
    document_id: int,
    data: DocumentRejection,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    if document.status != "pending":
        raise HTTPException(status_code=409, detail="Only pending documents can be rejected.")
    document.status = "rejected"
    document.rejection_reason = data.reason.strip()
    db.commit()
    return _document_payload(document)


@router.post("/{document_id}/reprocess")
def reprocess_document(
    document_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    if document.status != "approved":
        raise HTTPException(status_code=409, detail="Only approved documents can be reprocessed.")
    if document.processing_status == "processing":
        raise HTTPException(status_code=409, detail="This document is already being processed.")
    try:
        index_approved_document(db, document)
    except Exception:
        raise HTTPException(status_code=422, detail="Document reprocessing failed. The last successfully indexed version remains active.")
    return _document_payload(document)


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    if document.processing_status == "processing":
        raise HTTPException(status_code=409, detail="Wait for document processing to finish before deleting it.")
    try:
        original_content = download_stored_file(document.file_path)
    except StoredObjectNotFound:
        original_content = None
    except (StorageError, ValueError):
        logger.exception("Document storage could not be checked before deletion for document %s", document_id)
        raise HTTPException(status_code=503, detail="Document storage is unavailable. The record was kept.")

    try:
        vector_ids = json.loads(document.vector_ids or "[]")
        had_vectors = bool(vector_ids or document.status == "approved" or document.processing_status == "failed")
        if had_vectors:
            delete_document_vectors(document.id)
    except Exception:
        raise HTTPException(status_code=503, detail="Document vectors could not be removed. The record was kept.")

    try:
        delete_stored_file(document.file_path)
    except (StorageError, ValueError):
        logger.exception("Document storage cleanup failed for document %s", document_id)
        _restore_document_after_delete_failure(db, document, original_content, had_vectors)
        raise HTTPException(status_code=503, detail="The document file could not be removed. The record was kept.")
    db.delete(document)
    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Document record could not be deleted after storage cleanup")
        _restore_document_after_delete_failure(db, document, original_content, had_vectors)
        raise HTTPException(status_code=503, detail="The document record could not be deleted. Please retry cleanup.")
    logger.info("Admin %s deleted document %s", admin.id, document_id)
    return {"status": "success", "document_id": document_id}
