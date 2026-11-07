from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.cases.models import Case
from app.modules.complaints.models import Complaint, ComplaintStatus
from app.modules.complaints.schemas import (
    ComplaintApprove,
    ComplaintCreate,
    ComplaintUpdate,
)


def create_complaint(
    db: Session,
    user: User,
    payload: ComplaintCreate,
) -> Complaint:
    """Create a new complaint draft linked to an owned case."""
    case = db.get(Case, payload.case_id)

    # Enforce case ownership. Return 404 if case does not exist or belongs to another user.
    if case is None or case.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    complaint = Complaint(
        case_id=payload.case_id,
        user_id=user.id,
        category=payload.category,
        description_original=payload.description_original,
        description_draft=payload.description_draft or payload.description_original,
        language_code=payload.language_code,
        location_address=payload.location_address,
        location_ward=payload.location_ward,
        status=ComplaintStatus.DRAFT,
    )

    db.add(complaint)
    db.commit()
    db.refresh(complaint)

    return complaint


def get_complaints(
    db: Session,
    user: User,
    case_id: UUID | None = None,
) -> list[Complaint]:
    """Retrieve all complaints belonging to the authenticated citizen."""
    statement = (
        select(Complaint)
        .where(Complaint.user_id == user.id)
        .order_by(Complaint.created_at.desc())
    )

    if case_id is not None:
        statement = statement.where(Complaint.case_id == case_id)

    return list(db.scalars(statement).all())


def get_complaint(
    db: Session,
    user: User,
    complaint_id: UUID,
) -> Complaint:
    """Retrieve a specific complaint with owner-only access."""
    complaint = db.get(Complaint, complaint_id)

    if complaint is None or complaint.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found",
        )

    return complaint


def update_complaint(
    db: Session,
    user: User,
    complaint_id: UUID,
    payload: ComplaintUpdate,
) -> Complaint:
    """Update fields on a complaint draft. Only allowed before approval/submission."""
    complaint = get_complaint(db, user, complaint_id)

    if complaint.status not in (
        ComplaintStatus.DRAFT,
        ComplaintStatus.AWAITING_APPROVAL,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify a complaint that has been approved or submitted",
        )

    update_data = payload.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(complaint, field, value)

    db.commit()
    db.refresh(complaint)

    return complaint


def approve_complaint(
    db: Session,
    user: User,
    complaint_id: UUID,
    payload: ComplaintApprove | None = None,
) -> Complaint:
    """Record citizen approval of a complaint draft."""
    complaint = get_complaint(db, user, complaint_id)

    # Idempotent approval
    if complaint.status == ComplaintStatus.APPROVED:
        return complaint

    if complaint.status not in (
        ComplaintStatus.DRAFT,
        ComplaintStatus.AWAITING_APPROVAL,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot approve complaint in '{complaint.status.value}' status",
        )

    complaint.status = ComplaintStatus.APPROVED
    complaint.approved_at = datetime.now(UTC)

    db.commit()
    db.refresh(complaint)

    return complaint
