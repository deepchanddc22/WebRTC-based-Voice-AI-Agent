import logging
import time
from typing import Any

import httpx

from src.model.webrtc import IceServer

logger = logging.getLogger(__name__)

CLOUDFLARE_URL = (
    "https://rtc.live.cloudflare.com/v1/turn/keys/{key_id}/credentials/generate-ice-servers"
)
BLOCKED_PORT_SUFFIX = ":53"
REFRESH_FRACTION = 0.5
RETRY_SECONDS = 30.0


class TurnService:
    def __init__(
        self, client: httpx.AsyncClient, key_id: str, api_token: str, ttl_seconds: int
    ) -> None:
        self.client = client
        self.key_id = key_id
        self.api_token = api_token
        self.ttl_seconds = ttl_seconds
        self.cached: list[IceServer] = []
        self.refresh_at = 0.0

    @property
    def is_configured(self) -> bool:
        return bool(self.key_id and self.api_token)

    async def get_ice_servers(self) -> list[IceServer]:
        if not self.is_configured:
            return []
        if time.monotonic() >= self.refresh_at:
            await self.refresh()

        return self.cached

    async def refresh(self) -> None:
        try:
            response = await self.client.post(
                CLOUDFLARE_URL.format(key_id=self.key_id),
                headers={"Authorization": f"Bearer {self.api_token}"},
                json={"ttl": self.ttl_seconds},
            )
            response.raise_for_status()
            self.cached = self.parse_servers(response.json())
            self.refresh_at = time.monotonic() + self.ttl_seconds * REFRESH_FRACTION
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            logger.exception("Could not get TURN credentials from Cloudflare")
            self.refresh_at = time.monotonic() + RETRY_SECONDS

    def parse_servers(self, body: dict[str, Any]) -> list[IceServer]:
        entries: Any = body["iceServers"]
        if isinstance(entries, dict):
            entries = [entries]
        servers: list[IceServer] = []
        for entry in entries:
            urls = [url for url in entry["urls"] if BLOCKED_PORT_SUFFIX not in url]
            if urls:
                servers.append(
                    IceServer(
                        urls=urls,
                        username=entry.get("username"),
                        credential=entry.get("credential"),
                    )
                )

        return servers
