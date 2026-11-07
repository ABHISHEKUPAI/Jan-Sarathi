"""Router for citizen AI assistant conversations."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.assistant import service
from app.modules.assistant.schemas import ChatTurnRequest, ChatTurnResponse
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User

router = APIRouter(prefix="/cases", tags=["Citizen AI Assistant"])


@router.post(
    "/{case_id}/chat",
    response_model=ChatTurnResponse,
    summary="Interactive citizen chat turn with AI assistant",
)
def chat_with_assistant(
    case_id: UUID,
    payload: ChatTurnRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatTurnResponse:
    """Process a citizen's chat turn in a case.

    - Answers procedural inquiries backed by verified official documents and citations.
    - Extracts grievance categories and locations to automatically draft formal complaints.
    - Resolves responsible authorities deterministically via the verified jurisdiction registry.
    - Enforces citizen review before approval and locks approved complaints against tampering.
    """
    return service.process_citizen_turn(
        db=db,
        user=current_user,
        case_id=case_id,
        payload=payload,
    )
