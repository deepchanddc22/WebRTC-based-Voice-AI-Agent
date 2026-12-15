import asyncio

import pytest
from aiortc import RTCPeerConnection
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.app.application import create_app
from src.config.settings import Settings, get_settings
from src.controller import webrtc_controller
from tests.test_voice_session_service import FakeStt, FakeTts


def make_app(key: str) -> FastAPI:
    settings = Settings(deepgram_api_key=SecretStr(key))
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings

    return app


def make_offer() -> dict[str, str]:
    async def build() -> dict[str, str]:
        client = RTCPeerConnection()
        client.addTransceiver("audio", direction="sendrecv")
        client.createDataChannel("events")
        await client.setLocalDescription(await client.createOffer())
        offer = {"sdp": client.localDescription.sdp, "type": client.localDescription.type}
        await client.close()

        return offer

    return asyncio.run(build())


def test_offer_without_deepgram_key_returns_503() -> None:
    client = TestClient(make_app(""))

    response = client.post("/webrtc/offer", json=make_offer())

    assert response.status_code == 503
    assert response.json()["message"] == "DEEPGRAM_API_KEY is not set"


def test_offer_returns_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(webrtc_controller, "SttService", lambda api_key: FakeStt())
    monkeypatch.setattr(webrtc_controller, "TtsService", lambda api_key: FakeTts())
    app = make_app("key")

    response = TestClient(app).post("/webrtc/offer", json=make_offer())

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["type"] == "answer"
    assert "m=audio" in body["data"]["sdp"]
    assert len(app.state.sessions) == 1


def test_speak_without_session_returns_409() -> None:
    response = TestClient(make_app("key")).post("/webrtc/speak")

    assert response.status_code == 409


def test_speak_uses_latest_session(monkeypatch: pytest.MonkeyPatch) -> None:
    tts = FakeTts()
    monkeypatch.setattr(webrtc_controller, "SttService", lambda api_key: FakeStt())
    monkeypatch.setattr(webrtc_controller, "TtsService", lambda api_key: tts)
    client = TestClient(make_app("key"))
    client.post("/webrtc/offer", json=make_offer())

    response = client.post("/webrtc/speak")

    assert response.status_code == 200
    assert tts.spoken == [webrtc_controller.TEST_SENTENCE]
