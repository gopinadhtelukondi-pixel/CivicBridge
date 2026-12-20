"""Department administration and department-scoped officer access."""
import logging
import mimetypes
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.storage import StoredObjectNotFound, StorageError, download_stored_file
from app.database import get_db
from app.models.department import Department
from app.models.document import Document
from app.models.user import User
from app.schemas.admin import DepartmentCreate, DepartmentUpdate
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)
admin_router = APIRouter(prefix="/api/admin/departments", tags=["Admin Departments"])
officer_router = APIRouter(prefix="/api/officer", tags=["Officer"])


def _department_payload(department: Department):
    return {"id": department.id, "name": department.name, "description": department.description}


@admin_router.get("")
def list_departments(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    return [_department_payload(row) for row in db.query(Department).order_by(Department.name).all()]


@admin_router.post("", status_code=status.HTTP_201_CREATED)
def create_department(
    data: DepartmentCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    name = data.name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=422, detail="Department name must contain at least 2 characters.")
    if db.query(Department.id).filter(Department.name.ilike(name)).first():
        raise HTTPException(status_code=409, detail="A department with this name already exists.")
    department = Department(name=name, description=(data.description or "").strip() or None)
    db.add(department)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A department with this name already exists.")
    db.refresh(department)
    logger.info("Admin %s created department %s", admin.id, department.id)
    return _department_payload(department)


@admin_router.patch("/{department_id}")
def update_department(
    department_id: int,
    data: DepartmentUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    department = db.query(Department).filter(Department.id == department_id).first()
    if not department:
        raise HTTPException(status_code=404, detail="Department not found.")
    name = data.name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=422, detail="Department name must contain at least 2 characters.")
    duplicate = db.query(Department.id).filter(
        Department.name.ilike(name), Department.id != department_id
    ).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="A department with this name already exists.")
    department.name = name
    department.description = (data.description or "").strip() or None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A department with this name already exists.")
    db.refresh(department)
    return _department_payload(department)


@admin_router.delete("/{department_id}")
def delete_department(
    department_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    department = db.query(Department).filter(Department.id == department_id).first()
    if not department:
        raise HTTPException(status_code=404, detail="Department not found.")
    has_officers = db.query(User.id).filter(User.department_id == department_id).first()
    has_documents = db.query(Document.id).filter(Document.department_id == department_id).first()
    if has_officers or has_documents:
        raise HTTPException(status_code=409, detail="Reassign officers and documents before deleting this department.")
    db.delete(department)
    db.commit()
    return {"status": "success", "department_id": department_id}


@officer_router.get("/department")
def get_officer_department(
    db: Session = Depends(get_db),
    officer: User = Depends(require_roles(["officer"]))
):
    if not officer.department_id:
        raise HTTPException(status_code=409, detail="Your account has not been assigned to a department.")
    department = db.query(Department).filter(Department.id == officer.department_id).first()
    documents = db.query(Document).filter(
        Document.department_id == officer.department_id,
        Document.status == "approved",
        Document.vector_ids.is_not(None)
    ).order_by(Document.uploaded_at.desc()).all()
    return {
        "department": _department_payload(department) if department else None,
        "documents": [
            {
                "id": item.id,
                "title": item.title or item.filename,
                "filename": item.filename,
                "category": item.category,
                "description": item.description,
                "uploaded_at": item.uploaded_at
            }
            for item in documents
        ]
    }


@officer_router.get("/documents/{document_id}/download")
def download_officer_document(
    document_id: int,
    db: Session = Depends(get_db),
    officer: User = Depends(require_roles(["officer"]))
):
    if not officer.department_id:
        raise HTTPException(status_code=403, detail="Your account is not assigned to a department.")
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.department_id == officer.department_id,
        Document.status == "approved",
        Document.vector_ids.is_not(None)
    ).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        content = download_stored_file(document.file_path)
    except StoredObjectNotFound:
        raise HTTPException(status_code=404, detail="The stored document file is unavailable.")
    except (StorageError, ValueError):
        logger.exception("Officer document download failed for document %s", document_id)
        raise HTTPException(status_code=503, detail="Document storage is unavailable.")
    filename = quote(Path(document.filename).name, safe="")
    return Response(
        content=content,
        media_type=mimetypes.guess_type(document.filename)[0] or "application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
