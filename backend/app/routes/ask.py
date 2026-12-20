
import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.question import QuestionRequest, AnswerResponse
from app.models.user import User
from app.models.conversation import Conversation
from app.models.document import Document

from app.core.dependencies import get_current_user
from app.core.rate_limit import rate_limit
from app.services.conversation_service import (
    create_conversation,
    save_message,
    get_conversation_history
)
from app.rag.chain import answer_question


router = APIRouter(prefix="/api", tags=["Questions"])
logger = logging.getLogger(__name__)


def get_active_document_versions(db, department_id=None, today=None):
    today = today or date.today()
    allowed_query = db.query(Document.id, Document.version).filter(
        Document.status == "approved",
        Document.processing_status == "processed",
        (Document.valid_from.is_(None) | (Document.valid_from <= today)),
        (Document.valid_until.is_(None) | (Document.valid_until >= today)),
        Document.vector_ids.is_not(None)
    )
    if department_id is not None:
        allowed_query = allowed_query.filter(Document.department_id == department_id)
    return {str(document_id): version for document_id, version in allowed_query.all()}


@router.post(
    "/ask",
    response_model=AnswerResponse,
    dependencies=[Depends(rate_limit("ask", 12, 60))]
)
def ask_question(
    data: QuestionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    question = data.question.strip()

    if not question:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a question."
        )

    department_id = None
    if current_user.role == "officer":
        if current_user.department_id is None:
            raise HTTPException(status_code=403, detail="Your account is not assigned to a department.")
        department_id = current_user.department_id
    document_versions = get_active_document_versions(db, department_id=department_id)

    conversation = None
    is_new_conversation = data.conversation_id is None

    try:

        # Create a new conversation for the logged-in user
        if data.conversation_id is None:

            conversation = create_conversation(
                db=db,
                user_id=current_user.id,
                category=data.category,
                department_id=current_user.department_id if current_user.role == "officer" else None
            )

            conversation_id = conversation.id

        else:

            conversation_id = str(data.conversation_id)

            # Find the requested conversation
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id,
                Conversation.user_id == current_user.id,
                Conversation.department_id == (current_user.department_id if current_user.role == "officer" else None)
            ).first()

            # Do not allow access to another user's conversation
            if not conversation:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Conversation not found."
                )

            if conversation.category != data.category:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Conversation category mismatch."
                )

        # Retrieve previous conversation messages
        history = get_conversation_history(
            db=db,
            conversation_id=conversation_id
        )

        # Generate the RAG response
        result = answer_question(
            question=question,
            category=data.category,
            chat_history=history,
            document_versions=document_versions,
            department_id=department_id
        )

        # Persist both messages only after generation succeeds.
        save_message(
            db=db,
            conversation_id=conversation_id,
            role="user",
            content=question
        )
        save_message(
            db=db,
            conversation_id=conversation_id,
            role="assistant",
            content=result["answer"]
        )
        db.commit()

        return {
            "status": "success",
            "conversation_id": conversation_id,
            "question": question,
            "category": data.category,
            "answer": result["answer"],
            "sources": result["sources"],
            "source_status": result.get("source_status", "verified")
        }

    except HTTPException:
        raise

    except Exception:
        db.rollback()
        if is_new_conversation and conversation:
            db.delete(conversation)
            db.commit()
        logger.exception("Failed to process citizen question")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process your question right now."
        )
