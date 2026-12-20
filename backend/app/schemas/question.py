
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from uuid import UUID

from datetime import datetime

class ConversationMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime

class ConversationHistoryResponse(BaseModel):

    conversation_id: UUID
    category: str
    messages: list[ConversationMessageResponse]


    
class QuestionRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=2000
    )

    category: Literal[
        "Government Services",
        "Legal Assistance",
        "Police Assistance",
        "Healthcare"
    ]

    conversation_id: UUID | None = None

class SourceResponse(BaseModel):

    file_name: str = "Source"
    page: int | None = None
    category: str | None = None
    title: str | None = None
    url: str | None = None
    source_type: Literal["internal", "external"] = "internal"
    retrieved_at: str | None = None

class AnswerResponse(BaseModel):

    status: Literal["success"] = "success"

    conversation_id: UUID

    question: str

    category: str

    answer: str

    sources: list[SourceResponse]

    source_status: Literal["verified", "general", "unverified", "unavailable"] = "verified"
