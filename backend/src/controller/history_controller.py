from fastapi import APIRouter, HTTPException, Request

from src.model.api_response import ApiResponse
from src.model.history import ConversationResponse, MessageResponse
from src.repository.history_repository import HistoryRepository

router = APIRouter(prefix="/history", tags=["History"])


@router.get("")
async def list_conversations(
    request: Request, limit: int = 50
) -> ApiResponse[list[ConversationResponse]]:
    history: HistoryRepository = request.app.state.history
    rows = await history.list_conversations(limit)

    return ApiResponse(message="ok", data=[ConversationResponse.model_validate(r) for r in rows])


@router.get("/{session_id}")
async def list_messages(session_id: str, request: Request) -> ApiResponse[list[MessageResponse]]:
    history: HistoryRepository = request.app.state.history
    rows = await history.list_messages(session_id)
    if rows is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return ApiResponse(message="ok", data=[MessageResponse.model_validate(r) for r in rows])
