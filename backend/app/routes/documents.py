"""Admin document intake, approval and processing routes."""
import json
import logging
import os
import uuid
import zipfile
from datetime import date
from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.storage import UPLOAD_DIR, resolve_stored_file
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

    stored_path = UPLOAD_DIR / f"{uuid.uuid4()}{extension}"
    stored_path.write_bytes(content)
    document = Document(
        filename=original_name,
        title=(title or "").strip() or original_name,
        description=(description or "").strip() or None,
        category=category,
        department_id=department_id,
        uploaded_by=admin.id,
        file_path=str(stored_path),
        status="pending",
        processing_status="pending",
        valid_from=valid_from,
        valid_until=valid_until
    )
    try:
        _validate_readable_file(stored_path, extension)
        db.add(document)
        db.commit()
        db.refresh(document)
        logger.info("Admin %s uploaded document %s for review", admin.id, document.id)
        return _document_payload(document)
    except HTTPException:
        db.rollback()
        stored_path.unlink(missing_ok=True)
        raise
    except Exception:
        db.rollback()
        stored_path.unlink(missing_ok=True)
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
        vector_ids = json.loads(document.vector_ids or "[]")
        if vector_ids or document.status == "approved" or document.processing_status == "failed":
            delete_document_vectors(document.id)
    except Exception:
        raise HTTPException(status_code=503, detail="Document vectors could not be removed. The record was kept.")

    try:
        stored_path = resolve_stored_file(document.file_path)
    except ValueError:
        stored_path = None
    db.delete(document)
    db.commit()
    if stored_path:
        stored_path.unlink(missing_ok=True)
    logger.info("Admin %s deleted document %s", admin.id, document_id)
    return {"status": "success", "document_id": document_id}
