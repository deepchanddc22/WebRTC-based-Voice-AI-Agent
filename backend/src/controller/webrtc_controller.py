from fastapi import APIRouter, HTTPException, Request

from src.config.settings import SettingsDep
from src.constant.agent_prompt import VOICE_SYSTEM_PROMPT
from src.helper.chat_model import create_chat_model
from src.model.api_response import ApiResponse
from src.model.webrtc import AnswerResponse, OfferRequest
from src.service.agent_service import AgentService
from src.service.stt_service import SttService
from src.service.tts_service import TtsService
from src.service.voice_session_service import VoiceSessionService

TEST_SENTENCE = "Hello, this is your voice agent. Can you hear me clearly?"

router = APIRouter(prefix="/webrtc", tags=["WebRTC"])


@router.post("/offer")
async def accept_offer(
    offer: OfferRequest, request: Request, settings: SettingsDep
) -> ApiResponse[AnswerResponse]:
    key = settings.deepgram_api_key.get_secret_value()
    if not settings.groq_api_key.get_secret_value():
        raise HTTPException(status_code=503, detail="GROQ_API_KEY is not set")
    model = create_chat_model(settings.groq_api_key, settings.groq_model)
    agent = AgentService(model, VOICE_SYSTEM_PROMPT)
    session = VoiceSessionService(SttService(key), TtsService(key), agent)
    try:
        answer = await session.start(offer.sdp, offer.type)
    except RuntimeError as error:
        await session.stop()
        raise HTTPException(status_code=503, detail=str(error)) from error

    request.app.state.sessions.append(session)

    return ApiResponse(message="ok", data=AnswerResponse(sdp=answer.sdp, type=answer.type))


@router.post("/speak")
async def speak_test_sentence(request: Request) -> ApiResponse[None]:
    sessions: list[VoiceSessionService] = request.app.state.sessions
    if not sessions:
        raise HTTPException(status_code=409, detail="No active voice session")

    await sessions[-1].speak(TEST_SENTENCE)

    return ApiResponse(message="ok", data=None)
