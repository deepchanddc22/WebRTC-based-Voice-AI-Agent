from pydantic import BaseModel


class OfferRequest(BaseModel):
    sdp: str
    type: str


class AnswerResponse(BaseModel):
    sdp: str
    type: str


class IceServer(BaseModel):
    urls: list[str]
    username: str | None = None
    credential: str | None = None
