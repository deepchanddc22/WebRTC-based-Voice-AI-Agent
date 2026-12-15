from fastapi import APIRouter, HTTPException, Request

from src.config.settings import SettingsDep
from src.model.api_response import ApiResponse
from src.model.webrtc import AnswerResponse, OfferRequest
from src.service.stt_service import SttService
from src.service.voice_session_service import VoiceSessionService

router = APIRouter(prefix="/webrtc", tags=["WebRTC"])


@router.post("/offer")
async def accept_offer(
    offer: OfferRequest, request: Request, settings: SettingsDep
) -> ApiResponse[AnswerResponse]:
    session = VoiceSessionService(SttService(settings.deepgram_api_key.get_secret_value()))
    try:
        answer = await session.start(offer.sdp, offer.type)
    except RuntimeError as error:
        await session.stop()
        raise HTTPException(status_code=503, detail=str(error)) from error

    request.app.state.sessions.append(session)

    return ApiResponse(message="ok", data=AnswerResponse(sdp=answer.sdp, type=answer.type))
