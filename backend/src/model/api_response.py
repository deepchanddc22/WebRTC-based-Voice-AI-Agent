from typing import Generic, TypeVar

from pydantic import BaseModel, Field

Data = TypeVar("Data")


class ApiResponse(BaseModel, Generic[Data]):
    message: str
    status_code: int = Field(default=200, serialization_alias="statusCode")
    data: Data | None = None
