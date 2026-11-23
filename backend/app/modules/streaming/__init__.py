"""Real-time streaming module using WebSockets."""

from app.modules.streaming.manager import ws_manager
from app.modules.streaming.router import router

__all__ = ["router", "ws_manager"]
