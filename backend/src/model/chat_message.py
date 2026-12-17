from pydantic import BaseModel

from src.model.history import Role


class ChatMessage(BaseModel):
    role: Role
    text: str
