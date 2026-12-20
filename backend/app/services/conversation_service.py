'''
This file handles four operations:
1. Create a conversation.
2. Save a citizen's message.
3. Save the AI's response.
4. Retrieve previous messages.
'''


import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.conversation import Conversation, ChatMessage

logger = logging.getLogger(__name__)


def save_message(
    db: Session,
    conversation_id: str,
    role: str,
    content: str
):
    """Save a conversation message and refresh its activity timestamp."""
    if role not in {"user", "assistant"}:
        raise ValueError("Unsupported conversation message role")

    message = ChatMessage(
        conversation_id=conversation_id,
        role=role,
        content=content
    )
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id
    ).first()
    if not conversation:
        raise ValueError("Conversation not found")

    conversation.updated_at = datetime.now(timezone.utc)
    db.add(message)
    return message


def create_conversation(
    db: Session,
    user_id: str,
    category: str,
    department_id: int | None = None
):
    conversation = Conversation(
        id=str(uuid.uuid4()),
        user_id=user_id,
        category=category,
        department_id=department_id
    )

    try:
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

        logger.info(
            "Created conversation %s for user %s",
            conversation.id,
            user_id
        )

        return conversation

    except Exception:
        db.rollback()
        logger.exception("Failed to create conversation")
        raise


def get_user_conversations(db: Session, user_id: str, department_id: int | None = None):
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .filter(Conversation.department_id == department_id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .all()
    )

    return conversations


def get_conversation_history(db: Session, conversation_id: str):
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )
    return [
        {
            "id": message.id,
            "role": message.role,
            "content": message.content,
            "created_at": message.created_at
        }
        for message in messages
    ]


def delete_conversation(
    db: Session,
    conversation_id: str,
    user_id: str,
    department_id: int | None = None
):
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id,
        Conversation.department_id == department_id
    ).first()

    if not conversation:
        return False

    try:
        db.delete(conversation)
        db.commit()

        logger.info(
            "Deleted conversation %s belonging to user %s",
            conversation_id,
            user_id
        )

        return True

    except Exception:
        db.rollback()
        logger.exception("Failed to delete conversation")
        raise
