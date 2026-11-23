"""Schemas for real-time WebSocket streaming events and actions."""

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class StreamEventType(str, Enum):
    CONNECT_ACK = "connect_ack"
    PONG = "pong"
    TURN_STARTED = "turn_started"
    NODE_STARTED = "node_started"
    NODE_COMPLETED = "node_completed"
    MESSAGE_CHUNK = "message_chunk"
    TURN_COMPLETED = "turn_completed"
    ERROR = "error"


class StreamEventEnvelope(BaseModel):
    """Standardized event envelope sent to connected WebSocket clients."""

    event: StreamEventType = Field(..., description="Event type identifier")
    data: dict[str, Any] = Field(default_factory=dict, description="Event payload dictionary")
    timestamp: str = Field(..., description="ISO 8601 UTC timestamp")


class WebSocketIncomingAction(BaseModel):
    """Expected JSON payload sent from frontend/mobile client over WebSocket."""

    action: str = Field(..., description="Action name, e.g. 'ping', 'send_turn', 'authenticate'")
    text: str | None = Field(default=None, description="Citizen message text for 'send_turn'")
    citizen_approved: bool = Field(default=False, description="Approval flag for 'send_turn'")
