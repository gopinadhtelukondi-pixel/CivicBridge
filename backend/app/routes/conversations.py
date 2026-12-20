import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.conversation import Conversation

from app.core.dependencies import get_current_user
from app.services.conversation_service import get_conversation_history
from app.schemas.question import ConversationHistoryResponse

from app.schemas.conversation import ConversationListResponse
from app.services.conversation_service import get_user_conversations

from app.services.conversation_service import delete_conversation

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationHistoryResponse
)
def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Find conversation belonging to the logged-in user
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == current_user.id,
        Conversation.department_id == (current_user.department_id if current_user.role == "officer" else None)
    ).first()

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found."
        )

    # Retrieve conversation messages
    messages = get_conversation_history(
        db=db,
        conversation_id=conversation_id
    )

    return {
        "conversation_id": conversation.id,
        "category": conversation.category,
        "messages": messages
    }



@router.get(
    "/conversations",
    response_model=ConversationListResponse
)
def list_my_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    conversations = get_user_conversations(
        db=db,
        user_id=current_user.id,
        department_id=current_user.department_id if current_user.role == "officer" else None
    )

    return {
        "conversations": conversations,
        "total": len(conversations)
    }


@router.delete("/conversations/{conversation_id}")
def remove_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    deleted = delete_conversation(
        db=db,
        conversation_id=conversation_id,
        user_id=current_user.id,
        department_id=current_user.department_id if current_user.role == "officer" else None
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found."
        )

    return {
        "status": "success",
        "message": "Conversation deleted successfully."
    }
