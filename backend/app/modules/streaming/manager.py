"""Connection manager for real-time WebSocket case channels."""

import logging
from datetime import datetime, timezone
from typing import Any
from fastapi import WebSocket

from app.modules.streaming.schemas import StreamEventEnvelope, StreamEventType

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections grouped by case ID."""

    def __init__(self):
        self.active_connections: dict[str, set[WebSocket]] = {}

    async def connect(self, case_id: str, websocket: WebSocket):
        """Accept connection and associate with case ID channel."""
        await websocket.accept()
        if case_id not in self.active_connections:
            self.active_connections[case_id] = set()
        self.active_connections[case_id].add(websocket)
        logger.info("WebSocket connected to case %s (Total active: %d)", case_id, len(self.active_connections[case_id]))

    def disconnect(self, case_id: str, websocket: WebSocket):
        """Remove disconnected socket from case channel."""
        if case_id in self.active_connections:
            self.active_connections[case_id].discard(websocket)
            if not self.active_connections[case_id]:
                del self.active_connections[case_id]
        logger.info("WebSocket disconnected from case %s", case_id)

    async def send_personal_event(
        self,
        websocket: WebSocket,
        event: StreamEventType,
        data: dict[str, Any],
    ):
        """Send formatted event envelope to a specific socket."""
        envelope = StreamEventEnvelope(
            event=event,
            data=data,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        await websocket.send_json(envelope.model_dump())

    async def broadcast_to_case(
        self,
        case_id: str,
        event: StreamEventType,
        data: dict[str, Any],
    ):
        """Broadcast formatted event envelope to all sockets subscribed to case."""
        if case_id not in self.active_connections:
            return

        envelope = StreamEventEnvelope(
            event=event,
            data=data,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        payload = envelope.model_dump()

        dead_sockets: list[WebSocket] = []
        for ws in list(self.active_connections[case_id]):
            try:
                await ws.send_json(payload)
            except Exception as exc:
                logger.debug("Failed sending to socket on case %s: %s", case_id, exc)
                dead_sockets.append(ws)

        for dead_ws in dead_sockets:
            self.disconnect(case_id, dead_ws)


# Global singleton instance
ws_manager = ConnectionManager()
