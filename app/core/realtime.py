"""Live delivery: open WebSockets per user, in this process.

One server process is enough for EduTherapy today. To run several, replace `broadcast` with a
Redis pub/sub fan-out; the rest of the code only calls `hub.send_to_users`.
"""

import asyncio
import logging
from collections import defaultdict

from fastapi import WebSocket

log = logging.getLogger(__name__)


class Hub:
    def __init__(self) -> None:
        self._sockets: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, user_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._sockets[user_id].add(ws)

    async def disconnect(self, user_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._sockets[user_id].discard(ws)
            if not self._sockets[user_id]:
                self._sockets.pop(user_id, None)

    def online(self, user_id: str) -> bool:
        return bool(self._sockets.get(user_id))

    async def send_to_users(self, user_ids: list[str], event: dict) -> None:
        """Send one JSON event to every open socket of these users; drop sockets that fail."""
        targets = [(uid, ws) for uid in set(user_ids) for ws in list(self._sockets.get(uid, ()))]
        for uid, ws in targets:
            try:
                await ws.send_json(event)
            except Exception:  # closed or broken socket
                log.debug("dropping socket for %s", uid)
                await self.disconnect(uid, ws)


hub = Hub()
