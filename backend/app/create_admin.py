import getpass
import logging
import uuid

from app.core.security import hash_password
from app.database import SessionLocal
from app.models.user import User
from app.models.department import Department
from app.models.conversation import Conversation, ChatMessage
from app.models.document import Document

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_admin():

    db = SessionLocal()

    try:
        print("\n--- CivicBridge Admin Creation ---")

        full_name = input("Enter admin name: ").strip()
        email = input("Enter admin email: ").strip().lower()

        password = getpass.getpass("Enter admin password: ")
        confirm_password = getpass.getpass("Confirm password: ")

        if len(full_name) < 2:
            print("Name must contain at least 2 characters.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        if len(password) < 12:
            print("Admin password must contain at least 12 characters.")
            return

        existing_user = db.query(User).filter(
            User.email == email
        ).first()

        if existing_user:
            print("An account with this email already exists.")
            return

        admin = User(
            id=str(uuid.uuid4()),
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role="admin",
            is_active=True
        )

        db.add(admin)
        db.commit()

        print("\nAdmin account created successfully!")

    except Exception:
        db.rollback()
        logger.exception("Admin creation failed")
        print("Unable to create admin account.")

    finally:
        db.close()

if __name__ == "__main__":
    create_admin()
