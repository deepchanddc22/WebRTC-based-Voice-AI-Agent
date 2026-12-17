from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

Role = Literal["user", "assistant"]


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    started_at: datetime
    ended_at: datetime | None


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role: Role
    text: str
    created_at: datetime
