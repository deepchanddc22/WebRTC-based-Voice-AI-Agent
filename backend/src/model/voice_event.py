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


class InterruptEvent(BaseModel):
    type: Literal["interrupt"] = "interrupt"
    spoken_text: str


class TimingsEvent(BaseModel):
    type: Literal["timings"] = "timings"
    llm_first_token_ms: int
    tts_first_audio_ms: int
    first_audio_sent_ms: int


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    message: str


class StateEvent(BaseModel):
    type: Literal["state"] = "state"
    state: AgentState


VoiceEvent = TranscriptEvent | ReplyEvent | StateEvent | InterruptEvent | TimingsEvent | ErrorEvent
