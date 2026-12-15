from aiortc import RTCPeerConnection, RTCSessionDescription


class WebRtcTransport:
    def __init__(self) -> None:
        self.peer = RTCPeerConnection()

    async def accept_offer(self, sdp: str, offer_type: str) -> RTCSessionDescription:
        await self.peer.setRemoteDescription(RTCSessionDescription(sdp=sdp, type=offer_type))
        await self.peer.setLocalDescription(await self.peer.createAnswer())

        return self.peer.localDescription

    async def close(self) -> None:
        await self.peer.close()
