"""WebSocket API router for real-time case streaming channels."""

import logging
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.modules.auth.models import User
from app.modules.cases.models import Case
from app.modules.streaming.manager import ws_manager
from app.modules.streaming.schemas import StreamEventType
from app.modules.streaming.service import execute_agentic_case_turn_stream

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Real-Time Streaming"])


def _authenticate_token(db: Session, token: str | None) -> User | None:
    """Validate JWT token string and return User instance."""
    if not token:
        return None
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
        )
        user_id_str = payload.get("sub")
        if not user_id_str:
            return None
        user = db.get(User, UUID(user_id_str))
        return user
    except Exception as exc:
        logger.debug("WebSocket token authentication failed: %s", exc)
        return None


@router.websocket("/ws/cases/{case_id}")
async def websocket_case_channel(
    websocket: WebSocket,
    case_id: UUID,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Real-time bidirectional WebSocket channel for live case agent streaming."""
    case_str = str(case_id)

    # 1. Authenticate user from query parameter token
    user = _authenticate_token(db, token)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Authentication failed")
        return

    # 2. Multi-tenant case ownership verification
    case = db.get(Case, case_id)
    if not case or case.user_id != user.id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Case not found or access denied")
        return

    # 3. Connect to room
    await ws_manager.connect(case_str, websocket)

    # Send acknowledgment
    await ws_manager.send_personal_event(
        websocket,
        StreamEventType.CONNECT_ACK,
        {
            "case_id": case_str,
            "user_id": str(user.id),
            "status": "connected",
            "message": "Connected to Jan Sarathi real-time agent stream.",
        },
    )

    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action", "").lower()

            if action == "ping":
                await ws_manager.send_personal_event(
                    websocket,
                    StreamEventType.PONG,
                    {"ping": "pong"},
                )
            elif action == "send_turn":
                text = data.get("text", "")
                if not text:
                    await ws_manager.send_personal_event(
                        websocket,
                        StreamEventType.ERROR,
                        {"detail": "Field 'text' cannot be empty for 'send_turn'"},
                    )
                    continue

                approved = bool(data.get("citizen_approved", False))
                try:
                    await execute_agentic_case_turn_stream(
                        db=db,
                        user=user,
                        case_id=case_id,
                        user_input=text,
                        citizen_approved=approved,
                    )
                except Exception as err:
                    logger.error("Error executing streaming turn: %s", err, exc_info=True)
                    await ws_manager.send_personal_event(
                        websocket,
                        StreamEventType.ERROR,
                        {"detail": str(err)},
                    )
            else:
                await ws_manager.send_personal_event(
                    websocket,
                    StreamEventType.ERROR,
                    {"detail": f"Unknown action: '{action}'. Expected 'ping' or 'send_turn'."},
                )
    except WebSocketDisconnect:
        ws_manager.disconnect(case_str, websocket)
    except Exception as exc:
        logger.debug("WebSocket connection error on case %s: %s", case_str, exc)
        ws_manager.disconnect(case_str, websocket)
