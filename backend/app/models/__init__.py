#Identifies the models directory as a Python package.
from app.models.department import Department
from app.models.document import Document
from app.models.user import User
from app.models.conversation import ChatMessage, Conversation

__all__ = ["Department", "Document", "User", "ChatMessage", "Conversation"]
