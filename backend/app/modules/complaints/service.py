import secrets
from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.cases.models import Case
from app.modules.complaints.models import Complaint, ComplaintStatus, ComplaintUpvote
from app.modules.complaints.schemas import (
    ComplaintApprove,
    ComplaintCreate,
    ComplaintUpdate,
    SharedComplaintResponse,
    ShareLinkResponse,
    UpvoteToggleResponse,
)

_SHAREABLE_STATUSES = (
    ComplaintStatus.SUBMITTED,
    ComplaintStatus.ACKNOWLEDGED,
    ComplaintStatus.IN_PROGRESS,
    ComplaintStatus.RESOLVED,
    ComplaintStatus.CLOSED,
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


def ensure_share_token(
    db: Session,
    user: User,
    complaint_id: UUID,
) -> ShareLinkResponse:
    """Generate (if missing) and return a share token for a submitted complaint."""
    complaint = get_complaint(db, user, complaint_id)

    if complaint.status not in _SHAREABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only submitted complaints can be shared for community upvoting",
        )

    if not complaint.share_token:
        complaint.share_token = secrets.token_urlsafe(12)
        db.commit()
        db.refresh(complaint)

    return ShareLinkResponse(
        complaint_id=complaint.id,
        share_token=complaint.share_token,
    )


def get_shared_complaint(
    db: Session,
    share_token: str,
    current_user: User | None = None,
) -> SharedComplaintResponse:
    """Fetch sanitized public details of a shared complaint by share token."""
    complaint = db.scalar(
        select(Complaint).where(Complaint.share_token == share_token)
    )
    if complaint is None or complaint.status not in _SHAREABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shared complaint not found",
        )

    has_upvoted = False
    is_owner = False
    if current_user is not None:
        is_owner = complaint.user_id == current_user.id
        existing = db.scalar(
            select(ComplaintUpvote).where(
                ComplaintUpvote.complaint_id == complaint.id,
                ComplaintUpvote.user_id == current_user.id,
            )
        )
        has_upvoted = existing is not None

    return SharedComplaintResponse(
        id=complaint.id,
        category=complaint.category,
        description=complaint.description_draft or complaint.description_original,
        location_address=complaint.location_address,
        location_ward=complaint.location_ward,
        status=complaint.status,
        external_grievance_id=complaint.external_grievance_id,
        has_evidence=complaint.has_evidence,
        evidence_verified=complaint.evidence_verified,
        upvote_count=complaint.upvote_count,
        has_upvoted=has_upvoted,
        is_owner=is_owner,
        share_token=complaint.share_token,
        submitted_at=complaint.submitted_at,
        created_at=complaint.created_at,
    )


def toggle_complaint_upvote(
    db: Session,
    user: User,
    complaint_id: UUID,
) -> UpvoteToggleResponse:
    """Toggle an authenticated citizen's upvote on a shared submitted complaint."""
    complaint = db.get(Complaint, complaint_id)
    if complaint is None or complaint.status not in _SHAREABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found or not open for upvoting",
        )

    if complaint.user_id == user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot upvote your own complaint",
        )

    existing = db.scalar(
        select(ComplaintUpvote).where(
            ComplaintUpvote.complaint_id == complaint.id,
            ComplaintUpvote.user_id == user.id,
        )
    )

    if existing is not None:
        db.delete(existing)
        has_upvoted = False
    else:
        db.add(ComplaintUpvote(complaint_id=complaint.id, user_id=user.id))
        has_upvoted = True

    db.flush()
    total_upvotes = db.scalar(
        select(func.count(ComplaintUpvote.id)).where(
            ComplaintUpvote.complaint_id == complaint.id
        )
    ) or 0
    complaint.upvote_count = int(total_upvotes)
    db.commit()
    db.refresh(complaint)

    return UpvoteToggleResponse(
        complaint_id=complaint.id,
        upvote_count=complaint.upvote_count,
        has_upvoted=has_upvoted,
    )
