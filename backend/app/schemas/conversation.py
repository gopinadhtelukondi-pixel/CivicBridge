
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

class ConversationListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category: str
    created_at: datetime
    updated_at: datetime

class ConversationListResponse(BaseModel):
    conversations: list[ConversationListItem]
    total: int
