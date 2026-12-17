from pydantic import BaseModel, Field


class IngestRequest(BaseModel):
    source: str = Field(min_length=1, max_length=200, pattern=r"^[^#]+$")
    text: str = Field(min_length=1)


class IngestResponse(BaseModel):
    source: str
    chunks: int


class SourceSummary(BaseModel):
    source: str
    chunks: int


class KnowledgeHit(BaseModel):
    source: str
    content: str
    similarity: float


class TextEmbedding(BaseModel):
    dense: list[float]
    sparse_indices: list[int]
    sparse_values: list[float]
