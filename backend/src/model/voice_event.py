from typing import Literal

from pydantic import BaseModel

AgentState = Literal["listening", "thinking", "speaking"]


class TranscriptEvent(BaseModel):
    type: Literal["transcript"] = "transcript"
    text: str
    is_final: bool


class ReplyEvent(BaseModel):
    type: Literal["reply"] = "reply"
    text: str


class StateEvent(BaseModel):
    type: Literal["state"] = "state"
    state: AgentState


class InterruptEvent(BaseModel):
    type: Literal["interrupt"] = "interrupt"


VoiceEvent = TranscriptEvent | ReplyEvent | StateEvent | InterruptEvent
