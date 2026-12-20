from fastapi import APIRouter, HTTPException, Request

from src.config.settings import SettingsDep
from src.constant.agent_prompt import VOICE_SYSTEM_PROMPT
from src.helper.chat_model import create_chat_model
from src.model.api_response import ApiResponse
from src.model.webrtc import AnswerResponse, IceServer, OfferRequest
from src.service.agent_service import AgentService
from src.service.stt_service import SttService
from src.service.tts_service import TtsService
from src.service.turn_service import TurnService
from src.service.voice_session_service import VoiceSessionService

router = APIRouter(prefix="/webrtc", tags=["WebRTC"])


@router.get("/ice-servers")
async def list_ice_servers(request: Request) -> ApiResponse[list[IceServer]]:
    turn: TurnService = request.app.state.turn

    return ApiResponse(message="ok", data=await turn.get_ice_servers())


@router.post("/offer")
async def accept_offer(
    offer: OfferRequest, request: Request, settings: SettingsDep
) -> ApiResponse[AnswerResponse]:
    key = settings.deepgram_api_key.get_secret_value()
    if not settings.groq_api_key.get_secret_value():
        raise HTTPException(status_code=503, detail="GROQ_API_KEY is not set")
    model = create_chat_model(settings.groq_api_key, settings.groq_model)
    agent = AgentService(
        model, VOICE_SYSTEM_PROMPT, request.app.state.memory, request.app.state.knowledge
    )
    stt = SttService(
        key, eot_threshold=settings.eot_threshold, eot_timeout_ms=settings.eot_timeout_ms
    )
    sessions: dict[str, VoiceSessionService] = request.app.state.sessions
    session = VoiceSessionService(
        stt,
        TtsService(key),
        agent,
        request.app.state.history,
        settings.interrupt_min_words,
        lambda id: sessions.pop(id, None),
        await request.app.state.turn.get_ice_servers(),
    )
    try:
        answer = await session.start(offer.sdp, offer.type)
    except RuntimeError as error:
        await session.stop()
        raise HTTPException(status_code=503, detail=str(error)) from error

    sessions[session.session_id] = session

    return ApiResponse(message="ok", data=AnswerResponse(sdp=answer.sdp, type=answer.type))
