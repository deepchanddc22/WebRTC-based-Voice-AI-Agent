from fastapi import APIRouter

from src.model.api_response import ApiResponse

router = APIRouter(tags=["Health"])


@router.get("/health")
async def check_health() -> ApiResponse[None]:
    return ApiResponse(message="ok")
