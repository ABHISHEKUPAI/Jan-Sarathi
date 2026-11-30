from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rate_limiter import submission_limiter
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.cases.models import Case, Message
from app.modules.cases.schemas import (
    CaseApprovalRequest,
    CaseApprovalResponse,
    CaseCreate,
    CaseResponse,
    CaseUpdate,
    MessageCreate,
    MessageResponse,
)
from app.modules.complaints.models import Complaint

router = APIRouter(
    prefix="/cases",
    tags=["Cases"],
)


@router.post(
    "",
    response_model=CaseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_case(
    payload: CaseCreate | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    case_payload = payload or CaseCreate()
    case = Case(
        title=case_payload.title,
        service_type=case_payload.service_type,
        description=case_payload.description,
        user_id=current_user.id,
    )

    db.add(case)
    db.commit()
    db.refresh(case)

    return case


@router.get(
    "",
    response_model=list[CaseResponse],
)
def get_cases(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(Case)
        .where(Case.user_id == current_user.id)
        .order_by(Case.created_at.desc())
    )
    cases = db.scalars(statement).all()

    return cases


@router.get(
    "/{case_id}",
    response_model=CaseResponse,
)
def get_case(
    case_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    case = db.get(Case, case_id)

    if case is None or case.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    return case


@router.patch(
    "/{case_id}",
    response_model=CaseResponse,
)
def update_case(
    case_id: UUID,
    payload: CaseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    case = db.get(Case, case_id)

    if case is None or case.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    update_data = payload.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(case, field, value)

    db.commit()
    db.refresh(case)

    return case


@router.delete(
    "/{case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a chat/case and clear all associated messages and draft data",
)
def delete_case(
    case_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    case = db.get(Case, case_id)

    if case is None or case.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    db.delete(case)
    db.commit()


@router.post(
    "/{case_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_message(
    case_id: UUID,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    case = db.get(Case, case_id)

    if case is None or case.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    message = Message(
        case_id=case_id,
        content=payload.content,
    )

    db.add(message)
    db.commit()
    db.refresh(message)

    return message


@router.get(
    "/{case_id}/messages",
    response_model=list[MessageResponse],
)
def get_messages(
    case_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    case = db.get(Case, case_id)

    if case is None or case.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    statement = (
        select(Message)
        .where(Message.case_id == case_id)
        .order_by(Message.created_at.asc())
    )

    messages = db.scalars(statement).all()

    return messages


@router.post(
    "/{case_id}/approve",
    response_model=CaseApprovalResponse,
    summary="Human-in-the-loop cryptographic consent and dispatch unblocking",
    dependencies=[Depends(submission_limiter)],
)
def approve_case_endpoint(
    case_id: UUID,
    payload: CaseApprovalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseApprovalResponse:
    """Explicit citizen authorization gate requiring SHA-256 payload checksum match before submission."""
    case = db.get(Case, case_id)
    if case is None or case.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    complaint = db.scalar(
        select(Complaint)
        .where(Complaint.case_id == case.id)
        .order_by(Complaint.created_at.desc())
    )

    if not complaint or not complaint.description_draft:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No formulated complaint draft found on this case awaiting approval.",
        )

    # Checksum validation: Ensure citizen is approving the exact reviewed draft
    if (
        complaint.payload_checksum_sha256
        and payload.payload_checksum_sha256 != complaint.payload_checksum_sha256
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payload checksum mismatch. The complaint content has changed since you reviewed it. Please review the updated draft.",
        )

    # Execute LangGraph turn with explicit citizen approval
    from app.agents.service import execute_agentic_case_turn

    approval_note = f"[नागरिक अनुमोदन] सहमति प्रदान की गई (Checksum: {payload.payload_checksum_sha256[:8]})"
    if payload.notes:
        approval_note += f" - {payload.notes}"

    turn_result = execute_agentic_case_turn(
        db=db,
        user=current_user,
        case_id=case.id,
        user_input=approval_note,
        citizen_approved=True,
    )

    db.refresh(complaint)

    return CaseApprovalResponse(
        case_id=case.id,
        complaint_id=complaint.id,
        status=complaint.status.value,
        approved=True,
        payload_checksum_sha256=payload.payload_checksum_sha256,
        external_grievance_id=turn_result.get("external_grievance_id"),
        reply_message=turn_result.get(
            "reply_message", "आपकी शिकायत आधिकारिक रूप से दर्ज कर ली गई है।"
        ),
    )
