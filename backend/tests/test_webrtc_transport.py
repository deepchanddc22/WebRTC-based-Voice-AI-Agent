import pytest
from aiortc import RTCPeerConnection

from src.service.webrtc_transport import WebRtcTransport


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_accept_offer_returns_answer() -> None:
    client = RTCPeerConnection()
    client.addTransceiver("audio", direction="sendrecv")
    client.createDataChannel("events")
    await client.setLocalDescription(await client.createOffer())
    transport = WebRtcTransport()

    answer = await transport.accept_offer(client.localDescription.sdp, client.localDescription.type)

    assert answer.type == "answer"
    assert "m=audio" in answer.sdp
    assert "m=application" in answer.sdp
    await transport.close()
    await client.close()
