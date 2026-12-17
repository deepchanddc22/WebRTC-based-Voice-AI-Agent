from pydantic import BaseModel


class TurnEvent(BaseModel):
    event: str
    transcript: str = ""
