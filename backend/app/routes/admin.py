'''
Important security behaviour
- Citizens and officers receive 403 Forbidden when accessing admin endpoints.
- Administrators cannot change their own role through this API.
- Administrators cannot deactivate their own account through this API.
- Deactivated users cannot authenticate using get_current_user().

'''

import logging

from sqlalchemy import func
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_db
from app.models.department import Department
from app.models.user import User
from app.schemas.auth import UserResponse
from app.schemas.admin import DepartmentAssignment, UserRoleUpdate, UserStatusUpdate
from app.core.dependencies import require_roles


router = APIRouter(prefix="/admin", tags=["Admin"])

logger = logging.getLogger(__name__)


# Count currently active administrators
def count_active_admins(db: Session) -> int:
    return (
        db.query(func.count(User.id))
        .filter(
            User.role == "admin",
            User.is_active.is_(True)
        )
        .scalar()
    )


# 1. View all registered users
@router.get("/users", response_model=list[UserResponse])
def get_all_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    users = (
        db.query(User)
        .order_by(User.created_at.desc())
        .all()
    )

    return users


# 2. Update a user's role
@router.patch("/users/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: str,
    data: UserRoleUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    # Prevent changing own role
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own role."
        )

    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found."
        )

    # Prevent demoting the last active admin
    if (
        user.role == "admin"
        and user.is_active
        and data.role != "admin"
        and count_active_admins(db) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot remove the last active admin."
        )

    try:
        user.role = data.role
        if data.role != "officer":
            user.department_id = None

        db.commit()
        db.refresh(user)

        logger.info(
            "Admin %s changed role of user %s to %s",
            admin.id,
            user.id,
            user.role
        )

        return user

    except Exception:
        db.rollback()
        logger.exception("Failed to update user role")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update user role."
        )


@router.patch("/users/{user_id}/department")
def assign_user_department(
    user_id: str,
    data: DepartmentAssignment,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.role != "officer" and data.department_id is not None:
        raise HTTPException(status_code=409, detail="Only officer accounts can be assigned to a department.")
    department = None
    if data.department_id is not None:
        department = db.query(Department).filter(Department.id == data.department_id).first()
        if not department:
            raise HTTPException(status_code=404, detail="Department not found.")
    user.department = department
    db.commit()
    db.refresh(user)
    logger.info("Admin %s assigned department for user %s", admin.id, user.id)
    return {"id": user.id, "department_id": user.department_id, "department_name": department.name if department else None}


# 3. Activate or deactivate a user account
@router.patch("/users/{user_id}/status", response_model=UserResponse)
def update_user_status(
    user_id: str,
    data: UserStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(["admin"]))
):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found."
        )

    # Prevent self-deactivation
    if user.id == admin.id and not data.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account."
        )

    # Prevent deactivating the last active admin
    if (
        user.role == "admin"
        and user.is_active
        and not data.is_active
        and count_active_admins(db) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot deactivate the last active admin."
        )

    try:
        user.is_active = data.is_active

        db.commit()
        db.refresh(user)

        logger.info(
            "Admin %s changed account status for user %s",
            admin.id,
            user.id
        )

        return user

    except Exception:
        db.rollback()
        logger.exception("Failed to update user status")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update user status."
        )
