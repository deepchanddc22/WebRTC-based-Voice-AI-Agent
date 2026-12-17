from fastapi import APIRouter, HTTPException, Request

from src.model.api_response import ApiResponse
from src.model.knowledge import IngestRequest, IngestResponse, SourceSummary
from src.service.knowledge_service import KnowledgeService

router = APIRouter(prefix="/knowledge", tags=["Knowledge"])


@router.post("")
async def ingest_text(body: IngestRequest, request: Request) -> ApiResponse[IngestResponse]:
    knowledge: KnowledgeService = request.app.state.knowledge
    result = await knowledge.ingest(body.source, body.text)

    return ApiResponse(message="ok", data=result)


@router.get("")
async def list_sources(request: Request) -> ApiResponse[list[SourceSummary]]:
    knowledge: KnowledgeService = request.app.state.knowledge

    return ApiResponse(message="ok", data=await knowledge.list_sources())


@router.delete("/{source}")
async def delete_source(source: str, request: Request) -> ApiResponse[None]:
    knowledge: KnowledgeService = request.app.state.knowledge
    if await knowledge.delete_source(source) == 0:
        raise HTTPException(status_code=404, detail="Source not found")

    return ApiResponse(message="ok")
