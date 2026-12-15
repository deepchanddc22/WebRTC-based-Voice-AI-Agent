from typing import Literal

from pydantic import BaseModel


class TranscriptEvent(BaseModel):
    type: Literal["transcript"] = "transcript"
    text: str
    is_final: bool


class StateEvent(BaseModel):
    type: Literal["state"] = "state"
    state: Literal["listening", "thinking", "speaking"]


class InterruptEvent(BaseModel):
    type: Literal["interrupt"] = "interrupt"


VoiceEvent = TranscriptEvent | StateEvent | InterruptEvent
