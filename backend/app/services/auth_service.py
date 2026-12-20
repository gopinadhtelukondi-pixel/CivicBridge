'''
This service connects:
- User database model.
- Password hashing functions.
- JWT token generation.
- SQLAlchemy database session.
'''



import logging
import uuid

from sqlalchemy.orm import Session

from app.models.user import User

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token
)


logger = logging.getLogger(__name__)


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str
):

    # Normalize email
    email = email.strip().lower()
    full_name = full_name.strip()
    if len(full_name) < 2:
        raise ValueError("Name must contain at least 2 characters.")

    # Check whether email already exists
    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise ValueError(
            "An account with this email already exists."
        )

    try:

        # Hash password
        hashed_password = hash_password(password)

        # Create new user
        user = User(
            id=str(uuid.uuid4()),
            full_name=full_name,
            email=email,
            hashed_password=hashed_password,
            role="citizen",
            is_active=True
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        logger.info(
            "New citizen registered: %s",
            user.id
        )

        return user

    except Exception:

        db.rollback()

        logger.exception(
            "User registration failed"
        )

        raise


def authenticate_user(
    db: Session,
    email: str,
    password: str
):

    email = email.strip().lower()

    # Find user
    user = db.query(User).filter(
        User.email == email
    ).first()

    # Verify credentials
    if not user:
        return None

    if not verify_password(
        password,
        user.hashed_password
    ):
        return None

    # Check account status
    if not user.is_active:
        return None

    # Generate JWT
    access_token = create_access_token(
        user_id=user.id,
        role=user.role
    )

    return {
        "user": user,
        "access_token": access_token
    }
